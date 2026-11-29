// Quitar el ejemplo: `POST /api/v1/cargas/ejemplo/quitar` (solo quien puede cambiar proveedores, el Administrador). En una
// sola transacción y con auditoría, la API borra de la empresa de la sesión todo lo que lleva el código del ejemplo: ventas,
// stock, corridas del motor y órdenes o traslados que no salieron; productos y proveedores quedan eliminados. Responde 204
// (también si no había ejemplo), 403 si la persona no puede, y 409 `EJEMPLO_EN_USO` si una orden de compra o un traslado que
// ya salió usa el ejemplo: entonces no cambia nada y el mensaje de la API dice cuál.
import type { RespuestaApi } from "../api";

/** Interruptor del botón «Quitar el ejemplo y subir mis datos». Se deja por si hay que apagarlo de nuevo. */
export const QUITAR_EJEMPLO_DISPONIBLE: boolean = true;
export const RUTA_QUITAR_EJEMPLO = "/api/v1/cargas/ejemplo/quitar";

/** Lo que se le dice a la persona si el botón está apagado o la API publicada no tiene la ruta. */
export const TEXTO_SIN_QUITAR = "Todavía no se puede quitar el ejemplo desde aquí. Escríbenos y lo limpiamos antes de que subas tus datos.";
export const TEXTO_SIN_PERMISO = "Solo un Administrador de tu empresa puede quitar el ejemplo.";
export const TEXTO_EN_USO = "No pudimos quitar el ejemplo: una orden de compra o un traslado que ya salió usa productos del ejemplo. Escríbenos y lo vemos contigo.";

export type ResultadoQuitar = { ok: true } | { ok: false; mensaje: string };

/** Traduce la respuesta de la API a lo que ve la persona. */
export function resultadoDeQuitar(r: RespuestaApi<unknown>): ResultadoQuitar {
  if (r.ok) return { ok: true };
  if (r.estado === 404 || r.estado === 405) return { ok: false, mensaje: TEXTO_SIN_QUITAR };
  if (r.estado === 403 && r.error.codigo === "SIN_PERMISO") return { ok: false, mensaje: TEXTO_SIN_PERMISO };
  if (r.estado === 409 && r.error.codigo === "EJEMPLO_EN_USO") return { ok: false, mensaje: r.error.mensaje || TEXTO_EN_USO };
  return { ok: false, mensaje: r.error.mensaje };
}
