import { expect, it } from "vitest";

import { motivoSalud } from "./tablero";

const salud = (color: "verde" | "amarillo" | "rojo", dias: number | null, negativos = 0, total = 100) => ({
  color,
  dias_sin_stock: dias,
  negativos,
  total,
  fraccion_negativos: total ? negativos / total : 0,
});

it("al día no hay motivo que mostrar", () => {
  expect(motivoSalud(salud("verde", 0))).toBeNull();
});

it("dice qué falla y cómo seguir, en vez de «Datos con problemas»", () => {
  expect(motivoSalud(salud("rojo", 8))).toEqual({ texto: "Tu stock tiene 8 días: sube el de hoy", causas: ["stock"] });
  expect(motivoSalud(salud("amarillo", 2))).toEqual({ texto: "Tu stock tiene 2 días: sube el de hoy", causas: ["stock"] });
  expect(motivoSalud(salud("rojo", null))).toEqual({ texto: "Todavía no subes tu stock: súbelo", causas: ["stock"] });
  expect(motivoSalud(salud("rojo", 0, 7))).toEqual({ texto: "7 productos tienen stock negativo: revísalos", causas: ["negativos"] });
  expect(motivoSalud(salud("amarillo", 0, 1))).toEqual({ texto: "1 producto tiene stock negativo: revísalos", causas: ["negativos"] });
  expect(motivoSalud(salud("rojo", 5, 9))?.causas).toEqual(["stock", "negativos"]);
});
