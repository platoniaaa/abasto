"use server";

import { llamarApi } from "../../../lib/api";

export type ResultadoCalculo = { ok: true } | { ok: false; mensaje: string };

/**
 * Calcula con lo cargado y devuelve el resultado en vez de redirigir (la pantalla de cargas lo llama sola cuando ya están las
 * cuatro planillas, y la carga del ejemplo al terminar). Usa el nivel de servicio que la persona eligió en la configuración
 * inicial, igual que `calcular` de `(app)/acciones.ts`; sin respuesta rige el 95%.
 */
export async function calcularAhora(): Promise<ResultadoCalculo> {
  const arranque = await llamarApi<{ respuestas: Record<string, { nivel_servicio?: string }> }>("/api/v1/onboarding");
  const nivel = Number((arranque.ok && arranque.datos.respuestas.OB15?.nivel_servicio) || 0.95);
  const r = await llamarApi("/api/v1/calculos", { metodo: "POST", cuerpo: { nivel_servicio: nivel, dias_recientes: 90, dias_cobertura: 14 } });
  return r.ok ? { ok: true } : { ok: false, mensaje: r.error.mensaje };
}
