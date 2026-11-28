// Cómo se escriben fechas, horas y cantidades en pantalla. Solo da formato: todo número lo calcula la API.

/** `2026-11-04` como `04-11-2026`. */
export const fecha = (iso: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("-") : "—");

export const hora = (iso: string) => new Date(iso).toLocaleTimeString("es-CL", { hour: "2-digit", minute: "2-digit", timeZone: "America/Santiago" });

/** Una cantidad en `es-CL` con los hasta 4 decimales que guarda la base: sin redondeo escondido. */
export const cantidad = (n: number) => n.toLocaleString("es-CL", { maximumFractionDigits: 4 });

const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

/** `2026-09` (o un día de ese mes) como `septiembre 2026`. */
export const mesLargo = (iso: string) => `${MESES[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;

/** El día en Santiago de un instante, como `2026-11-04` (en `en-CA` las fechas se escriben así). */
export const diaEnSantiago = (iso: string) => new Date(iso).toLocaleDateString("en-CA", { timeZone: "America/Santiago" });

/** La hora de Santiago de 00:00 a 23:59, como la escriben los avisos de la API. */
export const hora24 = (iso: string) => new Date(iso).toLocaleTimeString("es-CL", { hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "America/Santiago" });
