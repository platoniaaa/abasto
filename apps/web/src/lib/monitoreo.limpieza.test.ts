import type { ErrorEvent } from "@sentry/nextjs";
import { describe, expect, test } from "vitest";

import { enmascararTexto, limpiarEventoWeb } from "./monitoreo";

const SOLICITUD = "3f2a9c4e-1b7d-4e55-8a60-0d9c2f1b7a34";
const EMPRESA = "0b9a2c6e-5d41-4c7a-9a52-7f1e3b8d6c10";
const USUARIO = "7c1d9e2a-3b44-4f6d-8e10-2a5b9c7d4e31";

function evento(parcial: Record<string, unknown>): ErrorEvent {
  return { type: undefined, ...parcial } as ErrorEvent;
}

function comoTexto(valor: unknown): string {
  return JSON.stringify(valor);
}

describe("RF-OPS-003.CA2 · RF-SEG-025.CA4 · valores con forma de dato personal", () => {
  test.each([
    ["ana@abasto.test", "[correo]"],
    ["ana.perez+pedidos@sub.abasto.cl", "[correo]"],
    ["ana%40abasto.test", "[correo]"],
    ["12.345.678-5", "[rut]"],
    ["12345678-5", "[rut]"],
    ["1.234.567-4", "[rut]"],
    ["12.345.678-K", "[rut]"],
    ["12345678-k", "[rut]"],
    ["+56 9 1234 5678", "[telefono]"],
    ["+56912345678", "[telefono]"],
    ["+1 415 555 2671", "[telefono]"],
    ["+34-612-345-678", "[telefono]"],
    ["912345678", "[telefono]"],
    ["9 1234 5678", "[telefono]"],
    ["22 123 4567", "[telefono]"],
    ["(22) 123 4567", "[telefono]"],
    ["221234567", "[telefono]"],
    ["41 234 5678", "[telefono]"],
  ])("%s sale enmascarado", (valor, mascara) => {
    expect(enmascararTexto(valor)).toBe(mascara);
    expect(enmascararTexto(`fallo con ${valor}, reintenta`)).toBe(`fallo con ${mascara}, reintenta`);
  });

  test.each([
    SOLICITUD,
    "0123456789abcdef0123456789abcdef",
    "0123456789012345",
    "123456789012",
    "12345678-1234-4234-8234-123456789012",
    "2026-11-01T12:34:56.789Z",
    "2026-11-01 12:34:56",
    "1730419200.123",
    "16.4.2",
    "127.0.0.1:4010",
    "192.168.100.200",
    "Versión 9f8e7d6",
    "/_next/static/chunks/4bd1b696-409494caf8c83275.js",
    "Algo falló de nuestro lado. Código de referencia: 3f2a.",
    "usuario0001",
    "pedido de 150 unidades a 2.500 pesos",
  ])("%s pasa sin cambios", (texto) => {
    expect(enmascararTexto(texto)).toBe(texto);
  });

  test("las consultas y los fragmentos de las direcciones se cortan, con o sin texto alrededor", () => {
    expect(enmascararTexto("https://web.test/clientes?nombre=Ana&x=1#seccion")).toBe("https://web.test/clientes");
    expect(enmascararTexto("fetch https://api.test/v1/a?token=abc falló")).toBe("fetch https://api.test/v1/a falló");
    expect(enmascararTexto("/clientes?nombre=Ana")).toBe("/clientes");
    expect(enmascararTexto("¿listo? sí")).toBe("¿listo? sí");
  });
});

describe("RF-OPS-003.CA2 · RF-SEG-025.CA4 · limpiarEventoWeb", () => {
  test("un correo y un RUT en el mensaje, en una miga de pan y en el texto de una excepción salen sin ninguno", () => {
    const sucio = evento({
      message: "falló para ana@abasto.test, RUT 12.345.678-5, fono +56 9 1234 5678",
      breadcrumbs: [
        { category: "console", message: "cliente 12345678-K ana@abasto.test", timestamp: 1730419200.123 },
        { category: "fetch", data: { url: "https://api.test/v1/clientes/12.345.678-5", status_code: 500 } },
      ],
      exception: {
        values: [{ type: "Error", value: "no se pudo cargar a ana@abasto.test (RUT 12.345.678-5)" }],
      },
      extra: { contacto: "ana@abasto.test", rut: "12.345.678-5", intentos: 3 },
      contexts: { cliente: { correo: "ana@abasto.test", telefono: "912345678" } },
      tags: { ruta: "/clientes/12.345.678-5", solicitud_id: SOLICITUD },
    });
    const limpio = limpiarEventoWeb(sucio);
    const texto = comoTexto(limpio);
    for (const dato of ["ana@abasto.test", "12.345.678", "12345678-K", "912345678", "1234 5678"]) {
      expect(texto).not.toContain(dato);
    }
    expect(limpio.message).toBe("falló para [correo], RUT [rut], fono [telefono]");
    expect(limpio.breadcrumbs?.[0]).toEqual({ category: "console", message: "cliente [rut] [correo]", timestamp: 1730419200.123 });
    expect(limpio.breadcrumbs?.[1]?.data).toEqual({ url: "https://api.test/v1/clientes/[rut]", status_code: 500 });
    expect(limpio.extra).toEqual({ contacto: "[correo]", rut: "[rut]", intentos: 3 });
    expect(limpio.contexts).toEqual({ cliente: { correo: "[correo]", telefono: "[telefono]" } });
    expect(limpio.tags).toEqual({ ruta: "/clientes/[rut]", solicitud_id: SOLICITUD });
  });

  test("el texto de la excepción sale reemplazado por su tipo, y por su código si lo trae; la traza se conserva", () => {
    const marcos = [{ filename: "app:///_next/static/chunks/page.js", function: "cargar", lineno: 12, colno: 34, in_app: true }];
    const limpio = limpiarEventoWeb(
      evento({
        exception: {
          values: [
            { type: "TypeError", value: "x es null para ana@abasto.test", stacktrace: { frames: marcos } },
            { type: "Error", value: "sin permiso", mechanism: { type: "generic", data: { codigo: "ACCESO_DENEGADO" } } },
            { type: "Error", value: "no es un código", mechanism: { type: "generic", data: { code: "ana@abasto.test" } } },
            { value: "sin tipo" },
          ],
        },
      }),
    );
    const valores = limpio.exception?.values ?? [];
    expect(valores.map((v) => v.value)).toEqual(["TypeError", "Error [ACCESO_DENEGADO]", "Error", "Error"]);
    expect(valores[0]?.stacktrace?.frames).toEqual(marcos);
    expect(comoTexto(limpio)).not.toContain("ana@abasto.test");
  });

  test("las cookies, las cabeceras, la consulta y el cuerpo de la solicitud salen borrados, y la consulta de las URL también", () => {
    const limpio = limpiarEventoWeb(
      evento({
        request: {
          url: "https://web.test/clientes?correo=ana@abasto.test&token=abc#seccion",
          method: "POST",
          cookies: { sesion: "abc" },
          headers: { Authorization: "Bearer abc", Cookie: "sesion=abc", "User-Agent": "x" },
          query_string: "correo=ana@abasto.test&token=abc",
          data: '{"rut":"12.345.678-5"}',
        },
        breadcrumbs: [
          { category: "navigation", data: { from: "/clientes?q=Ana", to: "/clientes/nuevo?rut=1#x" } },
          { category: "fetch", data: { url: "https://api.test/v1/a?token=abc", method: "GET", headers: { authorization: "Bearer abc", accept: "application/json" } } },
        ],
        contexts: {
          trace: { trace_id: "0123456789abcdef0123456789abcdef", data: { "http.url": "https://api.test/v1/a?x=1", "http.query": "?x=1", "url.query": "x=1" } },
        },
      }),
    );
    expect(limpio.request).toEqual({ url: "https://web.test/clientes", method: "POST" });
    expect(limpio.breadcrumbs?.[0]?.data).toEqual({ from: "/clientes", to: "/clientes/nuevo" });
    expect(limpio.breadcrumbs?.[1]?.data).toEqual({ url: "https://api.test/v1/a", method: "GET", headers: { accept: "application/json" } });
    expect(limpio.contexts?.trace).toEqual({
      trace_id: "0123456789abcdef0123456789abcdef",
      data: { "http.url": "https://api.test/v1/a" },
    });
    expect(comoTexto(limpio)).not.toMatch(/Bearer|sesion|token|ana@|nombre=/);
  });

  test("en user y tags quedan solo empresa_id, usuario_id (uuid), solicitud_id y la ruta", () => {
    const limpio = limpiarEventoWeb(
      evento({
        user: { id: USUARIO, email: "ana@abasto.test", username: "Ana Pérez", ip_address: "190.1.2.3" },
        tags: { empresa_id: EMPRESA, usuario_id: USUARIO, solicitud_id: SOLICITUD, ruta: "/", correo: "ana@abasto.test", runtime: "node" },
      }),
    );
    expect(limpio.user).toEqual({ id: USUARIO });
    expect(limpio.tags).toEqual({ empresa_id: EMPRESA, usuario_id: USUARIO, solicitud_id: SOLICITUD, ruta: "/" });
  });

  test("un usuario sin id uuid, o con el correo como id, sale sin user ni usuario_id", () => {
    const limpio = limpiarEventoWeb(
      evento({ user: { id: "ana@abasto.test", email: "ana@abasto.test" }, tags: { usuario_id: "ana@abasto.test", solicitud_id: SOLICITUD } }),
    );
    expect(limpio.user).toBeUndefined();
    expect(limpio.tags).toEqual({ solicitud_id: SOLICITUD });
  });

  test("solicitud_id se conserva en el evento", () => {
    const limpio = limpiarEventoWeb(evento({ tags: { solicitud_id: SOLICITUD }, message: `solicitud ${SOLICITUD}` }));
    expect(limpio.tags).toEqual({ solicitud_id: SOLICITUD });
    expect(limpio.message).toBe(`solicitud ${SOLICITUD}`);
  });

  test("un evento sin nada que limpiar pasa intacto, y la limpieza no modifica el evento original", () => {
    const original = evento({
      event_id: "0123456789abcdef0123456789abcdef",
      timestamp: 1730419200.123,
      platform: "javascript",
      release: "9f8e7d6",
      environment: "pruebas",
      level: "error",
      message: "Algo falló",
      request: { url: "https://web.test/", method: "GET" },
      tags: { solicitud_id: SOLICITUD },
      breadcrumbs: [{ category: "navigation", data: { from: "/", to: "/clientes" }, timestamp: 1730419200 }],
      exception: { values: [{ type: "TypeError", value: "TypeError", stacktrace: { frames: [{ function: "f", lineno: 1 }] } }] },
      contexts: { trace: { trace_id: "0123456789abcdef0123456789abcdef", span_id: "0123456789abcdef" } },
      extra: { intentos: 3 },
    });
    const copia = structuredClone(original);
    expect(limpiarEventoWeb(original)).toEqual(copia);
    expect(original).toEqual(copia);

    const sucio = evento({ message: "ana@abasto.test", tags: { correo: "x" } });
    const antes = structuredClone(sucio);
    limpiarEventoWeb(sucio);
    expect(sucio).toEqual(antes);
  });

  test("los campos del SDK no se tocan, ni siquiera sus referencias", () => {
    const metadatos = { capturedSpanScope: { id: 1 } };
    const sdk = { name: "sentry.javascript.nextjs", version: "11.8.0" };
    const limpio = limpiarEventoWeb(evento({ sdkProcessingMetadata: metadatos, sdk, modules: { next: "16.4.2" } }));
    expect(limpio.sdkProcessingMetadata).toBe(metadatos);
    expect(limpio.sdk).toBe(sdk);
    expect(limpio.modules).toEqual({ next: "16.4.2" });
  });

  test("una referencia circular no deja sin evento", () => {
    const circular: Record<string, unknown> = { correo: "ana@abasto.test" };
    circular.yo = circular;
    const limpio = limpiarEventoWeb(evento({ extra: { circular } }));
    const copia = limpio.extra?.circular as Record<string, unknown>;
    expect(copia.correo).toBe("[correo]");
    expect(copia.yo).toBe(copia);
  });
});
