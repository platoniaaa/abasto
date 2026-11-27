import { expect, it } from "vitest";

import { cantidad, fecha, hora } from "./formato";

it("las cantidades salen en es-CL con hasta 4 decimales y sin redondeo escondido", () => {
  expect(cantidad(12.341)).toBe("12,341");
  expect(cantidad(0.0001)).toBe("0,0001");
  expect(cantidad(99.9998)).toBe("99,9998");
  expect(cantidad(1234567.5)).toBe("1.234.567,5");
  expect(cantidad(-5)).toBe("-5");
  expect(cantidad(0)).toBe("0");
});

it("las fechas son dd-mm-aaaa y la hora es la de Santiago", () => {
  expect(fecha("2026-11-04")).toBe("04-11-2026");
  expect(fecha(null)).toBe("—");
  expect(hora("2026-11-04T15:30:00Z")).toContain("12:30");
});
