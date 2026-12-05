import { describe, expect, it } from "vitest";

import { mananaSantiago } from "./recepcion";

// Chile pasa a horario de verano el primer domingo de septiembre (a las 24:00 del sábado se adelanta a 01:00 del domingo: ese
// sábado dura 24 h, pero el domingo dura 23) y vuelve al de invierno el primer sábado de abril (un día de 25 h).
describe("mañana en Santiago es el día siguiente del calendario, no 24 horas después", () => {
  it("un día cualquiera", () => {
    expect(mananaSantiago(Date.UTC(2026, 11, 5, 15, 0))).toBe("2026-12-06");
  });

  it("el día que se adelanta la hora (domingo de 23 h): desde el sábado a las 23:30 es el domingo, no el lunes", () => {
    // Sábado 2026-09-05 23:30 hora de Santiago (UTC-4) = 2026-09-06 03:30 UTC.
    expect(mananaSantiago(Date.UTC(2026, 8, 6, 3, 30))).toBe("2026-09-06");
  });

  it("el día que se atrasa la hora (sábado de 25 h): en su primera hora mañana es el domingo, no el mismo sábado", () => {
    // Sábado 2026-04-04 00:30 en horario de verano (UTC-3) = 03:30 UTC. Sumarle 24 h cae en las 23:30 de ese mismo sábado (UTC-4).
    expect(mananaSantiago(Date.UTC(2026, 3, 4, 3, 30))).toBe("2026-04-05");
  });
});
