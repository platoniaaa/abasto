import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a) }));
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT:${ruta}`);
  },
  unstable_rethrow: (error: unknown) => {
    if (error instanceof Error && error.message.startsWith("REDIRECT:")) throw error;
  },
}));
const revalidar = vi.fn();
vi.mock("next/cache", () => ({ revalidatePath: (...a: unknown[]) => revalidar(...a) }));
vi.mock("next/headers", () => ({ headers: async () => new Headers() }));
const capturar = vi.hoisted(() => vi.fn());
vi.mock("@sentry/nextjs", () => ({ captureException: capturar }));

import { afinar, confirmar, empezar } from "./acciones";
import { PREGUNTAS } from "./catalogo";

const PREVIO = { error: null, dolor: "" };
const formulario = (campos: Record<string, string>) => {
  const datos = new FormData();
  for (const [k, v] of Object.entries(campos)) datos.set(k, v);
  return datos;
};
/** La API responde todo bien: las lecturas con su revisión, las escrituras sin cuerpo. */
const todoBien = async (_ruta: string, opciones?: { metodo?: string }) => (opciones?.metodo ? { ok: true, datos: null } : { ok: true, datos: { revision: 4 } });
const escrituras = () =>
  llamarApi.mock.calls.filter((c) => (c[1] as { metodo?: string } | undefined)?.metodo).map((c) => [c[0], (c[1] as { cuerpo?: unknown }).cuerpo]);

beforeEach(() => {
  llamarApi.mockReset().mockImplementation(todoBien);
  capturar.mockReset();
  revalidar.mockReset();
});

describe("empezar (la bienvenida)", () => {
  it.each([
    ["quiebres", "0.98"],
    ["sobrestock", "0.9"],
  ])("«%s» se traduce al nivel de OB15, queda también en OB02, completa el arranque y lleva a Inicio", async (dolor, nivel) => {
    await expect(empezar(PREVIO, formulario({ dolor }))).rejects.toThrow("REDIRECT:/inicio");
    expect(escrituras()).toEqual([
      ["/api/v1/onboarding/respuestas", { codigo: "OB15", valor: { nivel_servicio: nivel } }],
      ["/api/v1/onboarding/respuestas", { codigo: "OB02", valor: { dolor_principal: dolor } }],
      ["/api/v1/onboarding/completar", undefined],
    ]);
  });

  it.each([["no_se"], [""], ["inventado"]])("con «%s» no guarda nada (rige el valor por defecto) y completa igual", async (dolor) => {
    await expect(empezar(PREVIO, formulario(dolor ? { dolor } : {}))).rejects.toThrow("REDIRECT:/inicio");
    expect(escrituras()).toEqual([["/api/v1/onboarding/completar", undefined]]);
  });

  it("si no guarda el nivel, vuelve con el error y lo elegido, sin completar", async () => {
    llamarApi.mockImplementation(async (ruta: string, opciones?: { metodo?: string }) =>
      ruta === "/api/v1/onboarding/respuestas" ? { ok: false, estado: 409, error: { mensaje: "Cambió." } } : todoBien(ruta, opciones),
    );
    expect(await empezar(PREVIO, formulario({ dolor: "quiebres" }))).toEqual({ error: expect.stringContaining("No pude guardar tu respuesta"), dolor: "quiebres" });
    expect(escrituras().some((e) => e[0] === "/api/v1/onboarding/completar")).toBe(false);
  });

  it("sin conexión al guardar el nivel también vuelve con el error, y avisa al monitoreo", async () => {
    llamarApi.mockRejectedValue(new TypeError("fetch failed"));
    expect(await empezar(PREVIO, formulario({ dolor: "sobrestock" }))).toMatchObject({ error: expect.stringContaining("No lo sé todavía"), dolor: "sobrestock" });
    expect(capturar).toHaveBeenCalledTimes(1);
  });

  it("si no puede marcar el arranque como completado, igual lleva a Inicio", async () => {
    llamarApi.mockImplementation(async (ruta: string, opciones?: { metodo?: string }) => {
      if (ruta === "/api/v1/onboarding/completar") throw new TypeError("fetch failed");
      return todoBien(ruta, opciones);
    });
    await expect(empezar(PREVIO, formulario({ dolor: "no_se" }))).rejects.toThrow("REDIRECT:/inicio");
    expect(capturar).toHaveBeenCalledTimes(1);
  });
});

describe("confirmar", () => {
  it("OB01 y OB05 van también a la ficha de la empresa, con la revisión que leyó", async () => {
    expect(await confirmar("OB05", { sistema_ventas: "bsale" })).toBeNull();
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/empresa", { metodo: "PATCH", cuerpo: { sistema_ventas: "bsale" }, revision: 4 });
    expect(escrituras().at(-1)).toEqual(["/api/v1/onboarding/respuestas", { codigo: "OB05", valor: { sistema_ventas: "bsale" } }]);
  });

  it("las demás solo quedan en el arranque, y un rechazo se devuelve para mostrarlo", async () => {
    expect(await confirmar("OB08", { tipo_stock: "fisico" })).toBeNull();
    expect(escrituras()).toEqual([["/api/v1/onboarding/respuestas", { codigo: "OB08", valor: { tipo_stock: "fisico" } }]]);
    llamarApi.mockResolvedValue({ ok: false, error: { mensaje: "No tienes permiso." } });
    expect(await confirmar("OB08", { tipo_stock: "fisico" })).toBe("No tienes permiso.");
  });
});

describe("afinar (Configuración)", () => {
  const VACIO = { error: null, guardado: null };
  /** Una respuesta válida de la pregunta: la primera opción o un 1. */
  const valida = (codigo: string) =>
    Object.fromEntries(PREGUNTAS.find((p) => p.codigo === codigo)!.campos.map((c) => [c.nombre, c.tipo === "opciones" ? c.opciones![0]![0] : c.tipo === "numero" ? "1" : "algo"]));

  it("guarda una opción y los números como números, y refresca Configuración", async () => {
    expect(await afinar("OB14", VACIO, formulario({ reaccion_cliente: "se_va" }))).toEqual({ error: null, guardado: { reaccion_cliente: "se_va" } });
    expect(revalidar).toHaveBeenCalledWith("/configuracion");
    const conNumero = PREGUNTAS.find((p) => !p.porProveedor && p.codigo !== "OB01" && p.campos.some((c) => c.tipo === "numero"))!;
    expect((await afinar(conNumero.codigo, VACIO, formulario(valida(conNumero.codigo)))).error).toBeNull();
    const valor = (escrituras().at(-1)![1] as { valor: Record<string, unknown> }).valor;
    expect(Object.values(valor)).toContain(1);
  });

  it("revisa antes de guardar: falta un dato, una opción que no existe o un número inválido", async () => {
    expect((await afinar("OB14", VACIO, formulario({}))).error).toContain("Falta");
    expect((await afinar("OB14", VACIO, formulario({ reaccion_cliente: "otra" }))).error).toContain("Elige una de las opciones");
    const conNumero = PREGUNTAS.find((p) => !p.porProveedor && p.codigo !== "OB01" && p.campos.some((c) => c.tipo === "numero"))!;
    const campo = conNumero.campos.find((c) => c.tipo === "numero")!;
    expect((await afinar(conNumero.codigo, VACIO, formulario({ ...valida(conNumero.codigo), [campo.nombre]: "-3" }))).error).toContain("en números");
    expect(escrituras()).toEqual([]);
  });

  it("las de proveedores y OB01 no se responden aquí", async () => {
    expect((await afinar("OB11", VACIO, formulario({}))).error).toBe("Esta pregunta no se responde aquí.");
    expect((await afinar("OB01", VACIO, formulario({}))).error).toBe("Esta pregunta no se responde aquí.");
    expect(llamarApi).not.toHaveBeenCalled();
  });

  it("si la API lo rechaza, devuelve su mensaje y no refresca", async () => {
    llamarApi.mockResolvedValue({ ok: false, error: { mensaje: "No tienes permiso." } });
    expect(await afinar("OB14", VACIO, formulario({ reaccion_cliente: "espera" }))).toEqual({ error: "No tienes permiso.", guardado: null });
    expect(revalidar).not.toHaveBeenCalled();
  });
});


describe("empezar cuando el alta no alcanzó a guardar el rubro", () => {
  it("guarda el rubro en la ficha y en OB01 (con el nombre que ya tiene) antes de seguir a Inicio", async () => {
    llamarApi.mockImplementation(async (ruta: string, opciones?: { metodo?: string }) =>
      ruta === "/api/v1/empresa" && !opciones?.metodo ? { ok: true, datos: { revision: 2, nombre_fantasia: "Los Aromos" } } : todoBien(ruta, opciones),
    );
    await expect(empezar(PREVIO, formulario({ pedir_rubro: "si", rubro: "repuestos", dolor: "no_se" }))).rejects.toThrow("REDIRECT:/inicio");
    expect(escrituras()).toEqual([
      ["/api/v1/empresa", { rubro: "repuestos" }],
      ["/api/v1/onboarding/respuestas", { codigo: "OB01", valor: { nombre_fantasia: "Los Aromos", rubro: "repuestos" } }],
      ["/api/v1/onboarding/completar", undefined],
    ]);
  });

  it("sin rubro elegido no sigue: pide elegirlo y no completa el arranque", async () => {
    const estado = await empezar(PREVIO, formulario({ pedir_rubro: "si", dolor: "quiebres" }));
    expect(estado).toEqual({ error: "Elige a qué se dedica tu empresa.", dolor: "quiebres", rubro: "" });
    expect(escrituras()).toEqual([]);
  });

  it("si no se guarda el rubro, vuelve con el error y lo elegido", async () => {
    llamarApi.mockImplementation(async (ruta: string, opciones?: { metodo?: string }) =>
      ruta === "/api/v1/empresa" && opciones?.metodo ? { ok: false, estado: 409, error: { mensaje: "Cambió." } } : todoBien(ruta, opciones),
    );
    const estado = await empezar(PREVIO, formulario({ pedir_rubro: "si", rubro: "ferreteria" }));
    expect(estado).toEqual({ error: "No pude guardar a qué se dedica tu empresa. Prueba de nuevo.", dolor: "", rubro: "ferreteria" });
  });
});
