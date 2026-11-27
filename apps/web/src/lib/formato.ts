// Cómo se escriben fechas, horas y cantidades en pantalla. Solo da formato: todo número lo calcula la API.

/** `2026-11-04` como `04-11-2026`. */
export const fecha = (iso: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("-") : "—");

export const hora = (iso: string) => new Date(iso).toLocaleTimeString("es-CL", { hour: "2-digit", minute: "2-digit", timeZone: "America/Santiago" });

/** Una cantidad en `es-CL` con los hasta 4 decimales que guarda la base: sin redondeo escondido. */
export const cantidad = (n: number) => n.toLocaleString("es-CL", { maximumFractionDigits: 4 });
