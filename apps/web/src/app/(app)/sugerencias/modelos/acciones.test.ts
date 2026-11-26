import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const redirect = vi.fn((destino: string) => {
  throw new Error(`redirect:${destino}`);
});
vi.mock("../../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("next/navigation", () => ({ redirect: (destino: string) => redirect(destino) }));

import { elegirModelo } from "./acciones";
import { conParametros } from "./ruta";

const formulario = (campos: Record<string, string>) => {
  const datos = new FormData();
  for (const [k, v] of Object.entries(campos)) datos.set(k, v);
  return datos;
};

describe("conParametros", () => {
  it("cambia y quita parámetros y conserva los demás", () => {
    expect(conParametros("/sugerencias/modelos?p=a&p=b", { error: "x y", modelos: "1" })).toBe("/sugerencias/modelos?p=a&p=b&error=x+y&modelos=1");
    expect(conParametros("/sugerencias/s1?modelos=1&error=x", { modelos: null, error: null, ok: "Listo" })).toBe("/sugerencias/s1?ok=Listo");
  });
});

describe("elegirModelo", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    redirect.mockClear();
  });

  it("manda la elección de la persona y vuelve con la confirmación", async () => {
    const mensaje = "Desde ahora este producto usa mínimo fijo. Queda registrado que lo decidiste tú.";
    llamarApi.mockResolvedValue({ ok: true, datos: { cambiadas: 1, mensaje } });
    await expect(elegirModelo(["p1"], "/sugerencias/s1", null, formulario({ modo: "minimo_fijo", motivo: " exhibición " }))).rejects.toThrow();
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/modelos/elegir", {
      metodo: "POST",
      cuerpo: { alcance: "producto", producto_ids: ["p1"], modo: "minimo_fijo", motivo: "exhibición", confirmar_cobertura: false },
      idempotencia: expect.stringMatching(/^[0-9a-f-]{36}$/),
    });
    expect(redirect).toHaveBeenCalledWith(`/sugerencias/s1?ok=${new URLSearchParams({ ok: mensaje }).toString().slice(3)}`);
  });

  it("manda las unidades del mínimo que escribió la persona solo con el mínimo fijo, y una clave nueva cada vez", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: { cambiadas: 1, mensaje: "Listo" } });
    await expect(elegirModelo(["p1"], "/sugerencias/s1", null, formulario({ modo: "minimo_fijo", minimo_fijo: " 1.000 " }))).rejects.toThrow();
    await expect(elegirModelo(["p1"], "/sugerencias/s1", null, formulario({ modo: "periodico", minimo_fijo: "12" }))).rejects.toThrow();
    expect(llamarApi.mock.calls[0][1].cuerpo.minimo_fijo).toBe("1.000");
    expect(llamarApi.mock.calls[1][1].cuerpo).not.toHaveProperty("minimo_fijo");
    expect(llamarApi.mock.calls[0][1].idempotencia).not.toBe(llamarApi.mock.calls[1][1].idempotencia);
  });

  it("volver al de Abasto manda modo nulo", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: { cambiadas: 1, mensaje: "Listo" } });
    await expect(elegirModelo(["p1"], "/sugerencias/s1", null, formulario({ modo: "" }))).rejects.toThrow();
    expect(llamarApi.mock.calls[0][1].cuerpo).toMatchObject({ modo: null, motivo: null });
  });

  it("si hay que confirmar la cobertura vuelve a la tabla con la casilla", async () => {
    llamarApi.mockResolvedValue({ ok: false, error: { codigo: "CONFIRMACION_REQUERIDA", mensaje: "Ojo: 1.000 unidades son 200 días hábiles de venta." } });
    const tabla = "/sugerencias/modelos?p=p1&p=p2";
    await expect(elegirModelo(["p1", "p2"], "/sugerencias", tabla, formulario({ modo: "periodico", confirmar_cobertura: "on" }))).rejects.toThrow();
    expect(llamarApi.mock.calls[0][1].cuerpo.confirmar_cobertura).toBe(true);
    const destino = String(redirect.mock.calls[0][0]);
    expect(destino.startsWith("/sugerencias/modelos?p=p1&p=p2&modelos=1&confirmar=1&error=")).toBe(true);
  });
});
