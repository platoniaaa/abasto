import { llamarApi } from "../../lib/api";
import type { SesionApi } from "../../lib/entrada";

/** El texto al pie de lo que el plan gratis muestra recortado (decisión del fundador, 25-11-2026). Es solo la vista: la base guarda
 * todo y los cálculos usan la historia completa. Con Premium (sin límite de historial) no muestra nada. */
export const TEXTO_HISTORIAL = (meses: number) => `Ves los últimos ${meses} meses. Guardamos todo tu historial; con Premium lo ves completo.`;

export async function PieHistorial() {
  const r = await llamarApi<SesionApi>("/api/v1/sesion");
  const cupo = r.ok ? r.datos.empresa_activa?.cupos?.find((c) => c.clave === "historial_meses") : undefined;
  if (!cupo || cupo.limite === null) return null;
  return <p className="sec">{TEXTO_HISTORIAL(cupo.limite)}</p>;
}
