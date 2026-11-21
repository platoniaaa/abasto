import { expect, test } from "vitest";

import { cabecerasDeIp, ipDelVisitante } from "./ip_cliente";

test("RF-SEG-017.CA1 · sin cabecera de confianza no hay IP; con ella, la última entrada válida", () => {
  const h = new Headers({ "x-forwarded-for": "1.1.1.1, 203.0.113.9" });
  expect(ipDelVisitante(h, {})).toBeNull();
  expect(ipDelVisitante(h, { ABASTO_WEB_IP_CABECERA: "X-Forwarded-For" })).toBe("203.0.113.9");
  expect(ipDelVisitante(new Headers({ "x-forwarded-for": "no-ip" }), { ABASTO_WEB_IP_CABECERA: "x-forwarded-for" })).toBeNull();
});

test("RF-SEG-017.CA1 · la IP viaja a la API solo con la clave compartida", () => {
  const h = new Headers({ "x-forwarded-for": "203.0.113.9" });
  expect(cabecerasDeIp(h, { ABASTO_WEB_IP_CABECERA: "x-forwarded-for" })).toEqual({});
  expect(cabecerasDeIp(h, { ABASTO_WEB_IP_CABECERA: "x-forwarded-for", ABASTO_IP_CLAVE_WEB: "k" })).toEqual({
    "X-Abasto-Ip-Cliente": "203.0.113.9",
    "X-Abasto-Clave-Web": "k",
  });
});
