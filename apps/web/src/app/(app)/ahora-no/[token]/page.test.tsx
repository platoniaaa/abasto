// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const aviso = vi.hoisted(() => ({ actual: {} as { ok?: string; error?: string } }));
const dejarAviso = vi.fn();
const redirect = vi.fn((url: string) => {
  throw new Error(`redirect:${url}`);
});
vi.mock("../../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../../lib/aviso_pagina", () => ({ tomarAviso: async () => aviso.actual, dejarAviso: (...args: unknown[]) => dejarAviso(...args) }));
vi.mock("next/navigation", () => ({ redirect: (url: string) => redirect(url) }));
vi.mock("next/link", () => ({ default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a> }));

import { responderAhoraNo, responderEnlace } from "../../abastin/acciones";
import AhoraNoPorEnlace from "./page";

const TOKEN = "t".repeat(40);
const ENLACE = { orden_id: "o1", numero: 12, proveedor: "Ferretería Sur", texto: "¿Envío la orden a Ferretería Sur por $480.000?" };

describe("05 RF-ABA-152 · «Ahora no» desde el correo", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    dejarAviso.mockClear();
    redirect.mockClear();
    aviso.actual = {};
  });

  it("un texto puesto en ?ok= o ?error= de la dirección no se muestra como aviso de Abasto", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: ENLACE });
    const html = renderToStaticMarkup(
      await AhoraNoPorEnlace({ params: Promise.resolve({ token: TOKEN }), searchParams: Promise.resolve({ ok: "Ganaste un premio", error: "Llama ya" }) } as never),
    );
    expect(html).not.toContain("Ganaste un premio");
    expect(html).not.toContain("Llama ya");
    expect(html).toContain("OC N° 12 a Ferretería Sur");
  });

  it("el éxito que dejó la acción en la cookie sí se muestra, sin llamar a la API", async () => {
    aviso.actual = { ok: "Listo: no te vuelvo a preguntar por esta orden hoy." };
    const html = renderToStaticMarkup(await AhoraNoPorEnlace({ params: Promise.resolve({ token: TOKEN }) }));
    expect(html).toContain("no te vuelvo a preguntar");
    expect(llamarApi).not.toHaveBeenCalled();
  });

  it("las acciones dejan el aviso en la cookie y redirigen a la ruta limpia", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: { mensaje: "Listo." } });
    await expect(responderAhoraNo(TOKEN, new FormData())).rejects.toThrow(`redirect:/ahora-no/${TOKEN}`);
    expect(dejarAviso).toHaveBeenCalledWith(`/ahora-no/${TOKEN}`, { ok: "Listo." });
    llamarApi.mockResolvedValue({ ok: false, error: { mensaje: "El enlace venció." } });
    await expect(responderEnlace(TOKEN, "dale", "correo", `/aprobar/${TOKEN}`)).rejects.toThrow(`redirect:/aprobar/${TOKEN}`);
    expect(dejarAviso).toHaveBeenLastCalledWith(`/aprobar/${TOKEN}`, { error: "El enlace venció." });
  });
});
