// Las claves de plataforma que la web lee sin pedírselas a la API. El archivo lo genera
// `uv run python -m abasto_api.claves_web exportar` desde la semilla de `configuracion_plataforma` (D38), y una prueba de
// `calidad` exige que coincida con ella.
import claves from "./claves_web.generado.json";

export const CLAVES_WEB = claves;

export type ClaveWeb = keyof typeof claves;

export function clavesDeRetencion(): ClaveWeb[] {
  return (Object.keys(claves) as ClaveWeb[]).filter((clave) => clave.startsWith("retencion_"));
}
