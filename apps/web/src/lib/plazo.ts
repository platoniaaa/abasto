/** Lo que se espera en total a la API en una petición, aunque sean varias llamadas: menos que el `maxDuration` (60 s) de la función. */
export const PLAZO_TOTAL_MS = 50_000;

/** Al entrar, una invitación no se hace esperar: si la API no responde, se ofrece reintentar. */
export const PLAZO_AL_ENTRAR_MS = 3000;

/** Un solo plazo para llamadas encadenadas: cada una pide lo que queda, o su `maximo` si es menos. */
export type Presupuesto = (maximo?: number) => number;

export function presupuesto(totalMs: number = PLAZO_TOTAL_MS): Presupuesto {
  const limite = Date.now() + totalMs;
  return (maximo = totalMs) => Math.max(1, Math.min(maximo, limite - Date.now()));
}
