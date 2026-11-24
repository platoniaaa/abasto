import type { ErrorEvent } from "@sentry/nextjs";
import { describe, expect, test } from "vitest";

import { enmascararTexto, limpiarEventoWeb, limpiarTramoWeb, peticionSinDatos } from "./monitoreo";

// Sintético, con la forma de los enlaces: sirve a quien lo tenga, así que no puede quedar en el monitoreo.
const T = "Abc_123-xyZ.firma-9";

describe("RF-OPS-003.CA2 · los enlaces con token salen sin el token", () => {
  test.each([
    [`/invitacion/${T}`, "/invitacion/[token]"],
    [`/aprobar/${T}`, "/aprobar/[token]"],
    [`/proveedor/${T}`, "/proveedor/[token]"],
    [`/api/auth/reset-password/${T}`, "/api/auth/reset-password/[token]"],
    [`GET /invitacion/${T}`, "GET /invitacion/[token]"],
    [`GET /invitacion/${T}?error=x`, "GET /invitacion/[token]"],
    [`GET /correo/baja?token=${T}`, "GET /correo/baja"],
    [`POST "/restablecer?token=${T}" falló`, 'POST "/restablecer" falló'],
    [`https://web.test/aprobar/${T}/x?canal=w`, "https://web.test/aprobar/[token]/x"],
    [`volver=%2Finvitacion%2F${T}`, "volver=%2Finvitacion%2F[token]"],
    [`destino%3Ftoken%3D${T}%26x%3D1`, "destino%3Ftoken%3D[token]%26x%3D1"],
    [`token=${T}`, "token=[token]"],
  ])("%s", (texto, limpio) => {
    expect(enmascararTexto(texto)).toBe(limpio);
    expect(enmascararTexto(limpio)).toBe(limpio);
  });

  test.each(["/invitacion/[token]", "/_next/static/chunks/app/(publico)/proveedor/[token]/page-1.js", "/entrar/proveedor/google", "/proveedores", "/ordenes/7/aprobar", "¿listo? sí"])(
    "%s pasa sin cambios",
    (texto) => expect(enmascararTexto(texto)).toBe(texto),
  );

  test("en todo el evento: solicitud, transacción, migas, contexto de Next.js, referer y marcos de la traza", () => {
    const limpio = limpiarEventoWeb({
      type: undefined,
      transaction: `GET /invitacion/${T}`,
      request: { url: `https://web.test/invitacion/${T}?x=1`, method: "GET", headers: { referer: `https://web.test/aprobar/${T}` } },
      breadcrumbs: [{ category: "navigation", data: { from: `/invitacion/${T}`, to: `/aprobar/${T}?canal=w` } }],
      contexts: { nextjs: { request_path: `/invitacion/${T}`, router_path: "/invitacion/[token]" } },
      extra: { referer: `https://web.test/proveedor/${T}` },
      tags: { ruta: `/aprobar/${T}` },
      exception: { values: [{ type: "Error", value: "x", stacktrace: { frames: [{ filename: `https://web.test/invitacion/${T}`, abs_path: `https://web.test/invitacion/${T}`, lineno: 3 }] } }] },
    } as unknown as ErrorEvent);
    expect(JSON.stringify(limpio)).not.toContain(T);
    expect(limpio.transaction).toBe("GET /invitacion/[token]");
    expect(limpio.request).toEqual({ url: "https://web.test/invitacion/[token]", method: "GET" });
    expect(limpio.exception?.values?.[0]?.stacktrace?.frames?.[0]).toEqual({ filename: "https://web.test/invitacion/[token]", abs_path: "https://web.test/invitacion/[token]", lineno: 3 });
  });

  test("en los tramos: nombre y atributos", () => {
    const tramo = limpiarTramoWeb({ name: `GET /aprobar/${T}`, attributes: { "url.path": { type: "string", value: `/aprobar/${T}` }, "http.target": `/invitacion/${T}?x=1` } });
    expect(JSON.stringify(tramo)).not.toContain(T);
    expect(tramo.name).toBe("GET /aprobar/[token]");
  });

  test("la petición de un error del servidor llega al SDK sin token, y sin más cabecera que el código de la solicitud", () => {
    const estado = `%5B%22invitacion%22%2C%5B%22token%22%2C%22${T}%22%5D%5D`;
    expect(
      peticionSinDatos({
        path: `/invitacion/${T}?error=x`,
        method: "GET",
        headers: { referer: `https://web.test/invitacion/${T}`, cookie: `abasto_invitacion=${T}`, "next-router-state-tree": estado, "x-abasto-solicitud": "s" },
      }),
    ).toEqual({ path: "/invitacion/[token]", method: "GET", headers: { "x-abasto-solicitud": "s" } });
  });

  test("el costo sigue siendo lineal", () => {
    const inicio = performance.now();
    enmascararTexto("/invitacion/".repeat(15000) + " /a".repeat(15000) + "token=".repeat(15000));
    expect(performance.now() - inicio).toBeLessThan(1000);
  });
});
