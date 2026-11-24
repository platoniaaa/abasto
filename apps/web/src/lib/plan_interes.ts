import "server-only";

import { createHash } from "node:crypto";

import { type CodigoPlan, planElegido } from "./planes";

// La galleta del plan elegido en la portada (`COOKIE_PLAN_INTERES`) es del navegador: lleva la huella del correo de quien se registró con
// él, para que otra persona que entre ahí no pida un plan que no eligió.
const huella = (correo: string) => createHash("sha256").update(correo.trim().toLowerCase()).digest("hex");

export function valorPlanInteres(plan: CodigoPlan, correo: string): string {
  return `${plan}.${huella(correo)}`;
}

/** El plan, si la galleta es de esta persona y el plan es uno conocido. */
export function planDeInteres(valor: string | undefined, correo: string): CodigoPlan | null {
  const [plan, dueno] = (valor ?? "").split(".");
  return dueno === huella(correo) ? planElegido(plan) : null;
}
