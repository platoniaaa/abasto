import { describe, expect, test } from "vitest";

import { enmascararTexto, opcionesSentryWeb } from "./monitoreo";

const DSN = "https://k@o1.ingest.us.sentry.io/1";
const TRAZA = "0123456789abcdef0123456789abcdef";
const TRAMO = "0123456789abcdef";

function opciones() {
  const o = opcionesSentryWeb("pruebas", DSN, "abc");
  if (o === null) throw new Error("sin opciones");
  return o;
}

describe("RF-OPS-003.CA2 · RF-SEG-025.CA4 · las trazas salen sin datos personales", () => {
  test("beforeSendTransaction limpia el nombre, la solicitud y los tramos de una transacción", async () => {
    const transaccion = {
      type: "transaction",
      transaction: "GET /clientes/ana@abasto.test",
      request: { url: "https://web.test/clientes?q=ana@abasto.test", cookies: { s: "1" }, headers: { cookie: "a=b" } },
      spans: [
        {
          description: "GET https://api.test/personas/12.345.678-5?correo=ana@abasto.test",
          data: { "http.query": "correo=ana@abasto.test", "http.url": "https://api.test/x?tel=+56912345678" },
          span_id: TRAMO,
          trace_id: TRAZA,
        },
      ],
      contexts: { trace: { trace_id: TRAZA, span_id: TRAMO } },
    } as never;
    const salida = await opciones().beforeSendTransaction?.(transaccion, {});
    const texto = JSON.stringify(salida);
    expect(texto).not.toMatch(/ana@abasto|12\.345\.678|56912345678|a=b|correo=/);
    expect(texto).toContain("[correo]");
    expect(texto).toContain(TRAMO);
    expect(texto).toContain(TRAZA);
    expect(salida).not.toBe(transaccion);
    expect(JSON.stringify(transaccion)).toContain("ana@abasto.test");
  });

  test("beforeSendSpan limpia el nombre y los atributos de un tramo, y conserva sus identificadores", () => {
    const tramo = {
      name: "GET https://api.test/personas/ana@abasto.test?x=1",
      trace_id: TRAZA,
      span_id: TRAMO,
      start_timestamp: 1730000000.123,
      attributes: { "http.query": "x=1", "url.full": "https://api.test/p?correo=ana@abasto.test", "sentry.op": "http.client" },
    };
    const salida = opciones().beforeSendSpan?.(tramo as never);
    const texto = JSON.stringify(salida);
    expect(texto).not.toMatch(/ana@abasto|correo=|x=1/);
    expect(salida).toMatchObject({ trace_id: TRAZA, span_id: TRAMO, start_timestamp: 1730000000.123 });
    expect(texto).toContain("http.client");
  });
});

describe("RF-OPS-003.CA2 · el enmascarado tiene costo lineal", () => {
  test("180 KB de direcciones sin consulta se enmascaran en menos de un segundo", () => {
    const texto = "http://a/".repeat(20000);
    const inicio = performance.now();
    expect(enmascararTexto(texto)).toBe(texto);
    expect(performance.now() - inicio).toBeLessThan(1000);
  });

  test("la consulta y el fragmento se siguen cortando", () => {
    expect(enmascararTexto("ver http://a/b?q=1 y https://c/d#x")).toBe("ver http://a/b y https://c/d");
  });
});
