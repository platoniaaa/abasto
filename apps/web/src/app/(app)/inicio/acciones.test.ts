import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const redirect = vi.fn((destino: string) => {
  throw new Error(`redirect:${destino}`);
});
vi.mock("next/navigation", () => ({ redirect: (destino: string) => redirect(destino) }));
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));

import { responderRecepcion } from "./acciones";

const destino = () => new URL(String(redirect.mock.calls[0][0]), "https://abasto.test");

describe("04 RF-COM-035 · responder «¿Llegó el pedido?» desde Inicio", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    redirect.mockClear();
  });

  it("manda la respuesta con la revisión de la tarjeta, una clave nueva y el canal panel", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: { estado_texto: "Cerrada", mensaje: "Listo, registramos el pedido N.º 12 como recibido completo.", seguimiento_disponible: false } });
    await expect(responderRecepcion("oc-1", 3, "completo")).rejects.toThrow("redirect:/inicio?ok=");
    const [ruta, opciones] = llamarApi.mock.calls[0] as [string, { metodo: string; cuerpo: unknown; revision: number; idempotencia: string }];
    expect(ruta).toBe("/api/v1/ordenes/oc-1/pregunta-recepcion");
    expect(opciones).toMatchObject({ metodo: "POST", cuerpo: { respuesta: "completo", canal: "panel" }, revision: 3 });
    expect(opciones.idempotencia).toMatch(/^[0-9a-f-]{36}$/);
    expect(destino().searchParams.get("ok")).toBe("Listo, registramos el pedido N.º 12 como recibido completo.");
    expect(destino().searchParams.has("seguimiento")).toBe(false);
  });

  it("«Llegó completo» manda el día en que llegó, si la persona lo cambió", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: { estado_texto: "Cerrada", mensaje: "Listo.", seguimiento_disponible: false } });
    const datos = new FormData();
    datos.set("llego_el", "2026-12-01");
    await expect(responderRecepcion("oc-1", 3, "completo", datos)).rejects.toThrow("redirect:");
    expect(llamarApi.mock.calls[0][1].cuerpo).toEqual({ respuesta: "completo", canal: "panel", fecha_recepcion: "2026-12-01" });
  });

  it("si el pedido está atrasado, vuelve con el enlace al correo de seguimiento", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: { estado_texto: "Enviada", mensaje: "Anotado.", seguimiento_disponible: true } });
    await expect(responderRecepcion("oc-1", 3, "no_llego")).rejects.toThrow("redirect:");
    expect(llamarApi.mock.calls[0][1].cuerpo).toEqual({ respuesta: "no_llego", canal: "panel" });
    expect(destino().searchParams.get("seguimiento")).toBe("1");
  });

  it("un error de la API vuelve con su mensaje", async () => {
    llamarApi.mockResolvedValue({ ok: false, estado: 412, error: { codigo: "CONFLICTO", mensaje: "Alguien cambió esta OC." } });
    await expect(responderRecepcion("oc-1", 3, "completo")).rejects.toThrow("redirect:/inicio?error=");
    expect(destino().searchParams.get("error")).toBe("Alguien cambió esta OC.");
  });
});
