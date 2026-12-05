import { beforeEach, describe, expect, it, vi } from "vitest";

const URL_WEB = "https://abasto.test";
const dobles = vi.hoisted(() => ({ llamarApi: vi.fn() }));

vi.mock("../../../../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlWeb: "https://abasto.test" } }) }));
vi.mock("../../../../../lib/api", () => ({ llamarApi: dobles.llamarApi }));

import { POST } from "./route";

const CLAVE = "0b0c3a52-6d8e-4c35-9a1f-2f3e4d5c6b7a";
const OC = "7c9e6679-7425-40de-944b-e07fc1f90ae7";
const params = { params: Promise.resolve({ id: OC }) };

function pedir(cuerpo: unknown, origen: string | null = URL_WEB): Request {
  return new Request(`${URL_WEB}/flujo/recepciones/${OC}/responder`, {
    method: "POST",
    body: JSON.stringify(cuerpo),
    headers: { "Content-Type": "application/json", ...(origen ? { Origin: origen } : {}) },
  });
}

describe("04 RF-COM-035 · los botones de la tarjeta «¿Llegó el pedido?» del chat", () => {
  beforeEach(() => vi.resetAllMocks());

  it("un id que no es un UUID no llega a la API: no se pega a su dirección", async () => {
    for (const id of ["..", "oc-1", "x/../../abastin/propuestas/y/aprobar", "x?a=b", ""]) {
      const r = await POST(pedir({ revision: 3, respuesta: "completo" }), { params: Promise.resolve({ id }) });
      expect(r.status).toBe(404);
    }
    expect(dobles.llamarApi).not.toHaveBeenCalled();
  });

  it("rechaza otro origen sin llamar a la API", async () => {
    expect((await POST(pedir({ revision: 3, respuesta: "completo" }, "https://malo.example"), params)).status).toBe(403);
    expect(dobles.llamarApi).not.toHaveBeenCalled();
  });

  it("rechaza lo que no calza con la respuesta, sin llamar a la API", async () => {
    const linea = { linea_id: CLAVE, cantidad: "2" };
    for (const cuerpo of [
      { respuesta: "completo" },
      { revision: "3", respuesta: "no_llego" },
      { revision: 3, respuesta: "otra" },
      { revision: 3, respuesta: "completo", lineas: [linea] },
      { revision: 3, respuesta: "completo", fecha_nueva: "2026-12-20" },
      { revision: 3, respuesta: "no_llego", fecha_recepcion: "2026-12-01" },
      { revision: 3, respuesta: "parcial", lineas: [{ linea_id: "l1", cantidad: "2" }] },
      { revision: 3, respuesta: "parcial", lineas: [{ ...linea, cantidad: "-1" }] },
      { revision: 3, respuesta: "completo", fecha_recepcion: "ayer" },
    ]) {
      expect((await POST(pedir(cuerpo), params)).status).toBe(422);
    }
    expect(dobles.llamarApi).not.toHaveBeenCalled();
  });

  it("«Llegó parcial» con las cantidades que escribió la persona y la fecha en que llegó", async () => {
    dobles.llamarApi.mockResolvedValue({ ok: true, estado: 200, datos: { estado_texto: "Recepción parcial", mensaje: "Listo.", seguimiento_disponible: false }, cabeceras: new Headers() });
    const lineas = [{ linea_id: CLAVE, cantidad: "2,5" }];
    await POST(pedir({ revision: 3, respuesta: "parcial", fecha_recepcion: "2026-12-01", lineas, clave: CLAVE }), params);
    expect(dobles.llamarApi.mock.calls[0][1].cuerpo).toEqual({
      respuesta: "parcial",
      canal: "chat",
      fecha_recepcion: "2026-12-01",
      lineas: [{ linea_id: CLAVE, cantidad: "2.5" }],
    });
  });

  it("«No ha llegado» con fecha nueva y «Llegó completo» con el día en que llegó", async () => {
    dobles.llamarApi.mockResolvedValue({ ok: true, estado: 200, datos: { estado_texto: "Enviada", mensaje: "Anotado.", seguimiento_disponible: false }, cabeceras: new Headers() });
    await POST(pedir({ revision: 3, respuesta: "no_llego", fecha_nueva: "2026-12-20" }), params);
    await POST(pedir({ revision: 3, respuesta: "completo", fecha_recepcion: "2026-12-01" }), params);
    expect(dobles.llamarApi.mock.calls.map((c) => c[1].cuerpo)).toEqual([
      { respuesta: "no_llego", canal: "chat", fecha_nueva: "2026-12-20" },
      { respuesta: "completo", canal: "chat", fecha_recepcion: "2026-12-01" },
    ]);
  });

  it("llama a la API con la revisión, la clave de la tarjeta y el canal chat", async () => {
    const datos = { estado_texto: "Cerrada", mensaje: "Listo, registramos el pedido N.º 12 como recibido completo.", seguimiento_disponible: false };
    dobles.llamarApi.mockResolvedValue({ ok: true, estado: 200, datos, cabeceras: new Headers() });
    const r = await POST(pedir({ revision: 3, respuesta: "completo", clave: CLAVE }), params);
    expect(await r.json()).toEqual(datos);
    expect(dobles.llamarApi).toHaveBeenCalledWith(`/api/v1/ordenes/${OC}/pregunta-recepcion`, {
      metodo: "POST",
      cuerpo: { respuesta: "completo", canal: "chat" },
      revision: 3,
      idempotencia: CLAVE,
    });
  });

  it("sin una clave válida usa una nueva, y repite el error de la API", async () => {
    dobles.llamarApi.mockResolvedValue({ ok: false, estado: 412, error: { codigo: "CONFLICTO", mensaje: "Alguien cambió esta OC." }, cabeceras: new Headers() });
    const r = await POST(pedir({ revision: 3, respuesta: "no_llego", clave: "no-es-uuid" }), params);
    expect(r.status).toBe(412);
    expect(await r.json()).toEqual({ error: { mensaje: "Alguien cambió esta OC." } });
    const opciones = dobles.llamarApi.mock.calls[0][1] as { idempotencia: string };
    expect(opciones.idempotencia).toMatch(/^[0-9a-f-]{36}$/);
    expect(opciones.idempotencia).not.toBe("no-es-uuid");
  });
});
