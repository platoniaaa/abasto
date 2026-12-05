// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const aprueba = vi.hoisted(() => ({ valor: true }));
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../lib/rol", () => ({ planIncluye: async () => true, puedo: async () => aprueba.valor }));
vi.mock("./acciones", () => ({
  responderEnlace: Object.assign(vi.fn(), { bind: () => vi.fn() }),
  guardarEncargado: Object.assign(vi.fn(), { bind: () => vi.fn() }),
  guardarMiCanal: Object.assign(vi.fn(), { bind: () => vi.fn() }),
}));
const aviso = vi.hoisted(() => ({ actual: {} as { ok?: string; error?: string } }));
vi.mock("../../../lib/aviso_pagina", () => ({ tomarAviso: async () => aviso.actual, dejarAviso: vi.fn() }));
vi.mock("next/link", () => ({ default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a> }));

import { FormEncargado } from "../configuracion/EncargadoCompras";
import { FormMiCanal } from "../perfil/MiCanal";
import AprobarPorEnlace from "../aprobar/[token]/page";
import { AYUDA_ENCARGADO, BOTON_DALE_COMPRADOR, type Encargado, type MiCanal, NOTA_POR_DEFECTO } from "./companero";

function dom(html: string): HTMLElement {
  return new DOMParser().parseFromString(html, "text/html").body;
}

const ENCARGADO: Encargado = {
  principal: { id: "u1", nombre: "Ana" },
  reemplazo: null,
  por_defecto: true,
  candidatos: [
    { id: "u1", nombre: "Ana", rol: "administrador" },
    { id: "u2", nombre: "Beto", rol: "comprador" },
  ],
  revision: 3,
};

describe("05 RF-ABA-150 · encargado de compras", () => {
  it("dos listas con Administradores y Compradores, reemplazo opcional y nota por defecto", () => {
    const d = dom(renderToStaticMarkup(<FormEncargado datos={ENCARGADO} accion={() => undefined} />));
    const principal = d.querySelector<HTMLSelectElement>('select[name="principal_id"]');
    const reemplazo = d.querySelector<HTMLSelectElement>('select[name="reemplazo_id"]');
    expect([...(principal?.options ?? [])].map((o) => o.textContent)).toEqual(["Ana (Administrador)", "Beto (Comprador)"]);
    expect([...(reemplazo?.options ?? [])].map((o) => o.textContent)).toEqual(["Sin reemplazo", "Ana (Administrador)", "Beto (Comprador)"]);
    expect(d.textContent).toContain("Encargado");
    expect(d.textContent).toContain("Reemplazo (opcional)");
    expect(d.textContent).toContain(NOTA_POR_DEFECTO);
    expect(AYUDA_ENCARGADO).toContain("Abasto le habla primero a esta persona");
  });

  it("sin la nota cuando el Administrador ya eligió", () => {
    const d = dom(renderToStaticMarkup(<FormEncargado datos={{ ...ENCARGADO, por_defecto: false }} accion={() => undefined} />));
    expect(d.textContent).not.toContain(NOTA_POR_DEFECTO);
  });
});

describe("05 RF-ABA-151 · dónde te habla Abasto", () => {
  const MI: MiCanal = {
    canal: "app",
    elegido: null,
    revision: 0,
    opciones: [
      { canal: "app", disponible: true, motivo: null },
      { canal: "correo", disponible: true, motivo: null },
      { canal: "whatsapp", disponible: false, motivo: "Primero vincula tu WhatsApp." },
    ],
  };

  it("la app siempre disponible; WhatsApp sin vincular queda deshabilitado con su motivo y el enlace para vincular", () => {
    const d = dom(renderToStaticMarkup(<FormMiCanal datos={MI} accion={() => undefined} />));
    const radios = [...d.querySelectorAll<HTMLInputElement>('input[name="canal"]')];
    expect(radios.map((r) => [r.value, r.disabled])).toEqual([["app", false], ["correo", false], ["whatsapp", true]]);
    expect(d.textContent).toContain("Solo en la app");
    expect(d.textContent).toContain("(siempre disponible)");
    expect(d.textContent).toContain("Primero vincula tu WhatsApp.");
    expect(d.querySelector('a[href="/abastin#mis-canales"]')).not.toBeNull();
  });

  it("sin elección propia no marca nada como elegido: dice que rige el de la empresa, también con Teams", () => {
    const d = dom(renderToStaticMarkup(<FormMiCanal datos={{ ...MI, canal: "teams", elegido: null }} accion={() => undefined} />));
    const radios = [...d.querySelectorAll<HTMLInputElement>('input[name="canal"]')];
    expect(radios.some((r) => r.defaultChecked)).toBe(false);
    expect(radios.every((r) => r.required)).toBe(true);
    expect(d.textContent).toContain("Hoy rige el de la empresa: Teams.");
  });

  it("marca lo que la persona eligió", () => {
    const d = dom(renderToStaticMarkup(<FormMiCanal datos={{ ...MI, canal: "correo", elegido: "correo" }} accion={() => undefined} />));
    const marcado = [...d.querySelectorAll<HTMLInputElement>('input[name="canal"]')].filter((r) => r.defaultChecked);
    expect(marcado.map((r) => r.value)).toEqual(["correo"]);
    expect(d.textContent).not.toContain("rige el de la empresa");
  });

  it("en Gratis dice que es de Premium y Corporativo", () => {
    const gratis: MiCanal = {
      ...MI,
      opciones: [MI.opciones[0], { canal: "correo", disponible: false, motivo: "Disponible en Premium y Corporativo." }, { canal: "whatsapp", disponible: false, motivo: "Disponible en Premium y Corporativo." }],
    };
    const d = dom(renderToStaticMarkup(<FormMiCanal datos={gratis} accion={() => undefined} />));
    expect(d.textContent).toContain("Disponible en Premium y Corporativo.");
    expect(d.querySelector('a[href="/abastin#mis-canales"]')).toBeNull();
  });
});

describe("05 RF-ABA-146 · el enlace firmado ya no descarta", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    llamarApi.mockResolvedValue({ ok: true, datos: { orden_id: "o1", numero: 12, proveedor: "Ferretería Sur", monto_texto: "$480.000" } });
    aprueba.valor = true;
    aviso.actual = {};
  });

  async function pagina(): Promise<HTMLElement> {
    const html = renderToStaticMarkup(await AprobarPorEnlace({ params: Promise.resolve({ token: "t".repeat(40) }), searchParams: Promise.resolve({}) }));
    return dom(html);
  }

  it("ofrece «Ahora no» con motivo en vez de «No, descartar»", async () => {
    const d = await pagina();
    expect(d.textContent).not.toContain("descartar");
    expect(d.querySelector("summary")?.textContent).toBe("Ahora no");
    expect(d.querySelectorAll('input[name="motivo"]').length).toBe(4);
  });

  it("al Comprador encargado le dice que su «dale» pide el visto bueno", async () => {
    aprueba.valor = false;
    const d = await pagina();
    expect(d.querySelector("button")?.textContent).toBe(BOTON_DALE_COMPRADOR);
  });

  it("al Administrador que el dueño dejó fuera de los aprobadores también (lo dice la API)", async () => {
    llamarApi.mockResolvedValue({
      ok: true,
      datos: { orden_id: "o1", numero: 12, proveedor: "Ferretería Sur", monto_texto: "$480.000", aprueba: false, envia: true },
    });
    const d = await pagina();
    expect(d.querySelector("button")?.textContent).toBe(BOTON_DALE_COMPRADOR);
    expect(d.textContent).toContain("le pido el visto bueno a un Administrador");
  });

  it("un texto puesto en ?ok= o ?error= de la dirección no se muestra; el que dejó la acción sí", async () => {
    const conConsulta = async (): Promise<HTMLElement> =>
      dom(renderToStaticMarkup(await AprobarPorEnlace({ params: Promise.resolve({ token: "t".repeat(40) }), searchParams: Promise.resolve({ ok: "Tu premio", error: "Llama ya" } as never) })));
    const d = await conConsulta();
    expect(d.textContent).not.toContain("Tu premio");
    expect(d.textContent).not.toContain("Llama ya");
    aviso.actual = { ok: "Aprobaste la orden." };
    expect((await conConsulta()).textContent).toContain("Aprobaste la orden.");
  });
});
