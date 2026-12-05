import { beforeEach, describe, expect, it, vi } from "vitest";

const URL_WEB = "https://abasto.test";
const dobles = vi.hoisted(() => ({ llamarApi: vi.fn() }));

vi.mock("../../../../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlWeb: "https://abasto.test" } }) }));
vi.mock("../../../../../lib/api", () => ({ llamarApi: dobles.llamarApi }));

import { POST } from "./route";

const CLAVE = "0b0c3a52-6d8e-4c35-9a1f-2f3e4d5c6b7a";
const params = { params: Promise.resolve({ id: "oc-1" }) };

function pedir(cuerpo: unknown, origen: string | null = URL_WEB): Request {
  return new Request(`${URL_WEB}/flujo/recepciones/oc-1/responder`, {
    method: "POST",
    body: JSON.stringify(cuerpo),
    headers: { "Content-Type": "application/json", ...(origen ? { Origin: origen } : {}) },
  });
}

describe("04 RF-COM-035 · los botones de la tarjeta «¿Llegó el pedido?» del chat", () => {
  beforeEach(() => vi.resetAllMocks());

  it("rechaza otro origen sin llamar a la API", async () => {
    expect((await POST(pedir({ revision: 3, respuesta: "completo" }, "https://malo.example"), params)).status).toBe(403);
    expect(dobles.llamarApi).not.toHaveBeenCalled();
  });

  it("solo acepta «Llegó completo» y «No ha llegado», con la revisión de la tarjeta", async () => {
    for (const cuerpo of [{ respuesta: "completo" }, { revision: 3, respuesta: "parcial" }, { revision: "3", respuesta: "no_llego" }]) {
      expect((await POST(pedir(cuerpo), params)).status).toBe(422);
    }
    expect(dobles.llamarApi).not.toHaveBeenCalled();
  });

  it("llama a la API con la revisión, la clave de la tarjeta y el canal chat", async () => {
    const datos = { estado_texto: "Cerrada", mensaje: "Listo, registramos el pedido N.º 12 como recibido completo.", seguimiento_disponible: false };
    dobles.llamarApi.mockResolvedValue({ ok: true, estado: 200, datos, cabeceras: new Headers() });
    const r = await POST(pedir({ revision: 3, respuesta: "completo", clave: CLAVE }), params);
    expect(await r.json()).toEqual(datos);
    expect(dobles.llamarApi).toHaveBeenCalledWith("/api/v1/ordenes/oc-1/pregunta-recepcion", {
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
