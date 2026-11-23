import "server-only";

// Reautenticación con el código de la segunda clave (B10; 06 RF-SEG-012): antes de una acción delicada (canales, monto máximo,
// integración, precios, restablecer la 2FA de otra persona), la web verifica el código con Better Auth sobre la sesión abierta.
// El gancho de `servidor.ts` deja `segundo_factor_verificado_en` y `reautenticado_en` en la sesión, y el token siguiente lleva
// `mfa_en` reciente: la API lo exige con `exigir_reautenticacion_con_codigo`.
import { cookies, headers } from "next/headers";

import { copiarCookies, llamarAuth } from "./manejador";
import { limpiarCodigo } from "./segunda_clave";

export type ResultadoCodigo = { ok: true } | { ok: false; error: string };

export const TEXTO_CODIGO_MALO = "El código no es correcto o ya cambió. Prueba con el que muestra ahora tu app.";

/** Sin código (campo vacío) no hace nada y devuelve `null`: la API dirá si la acción lo necesitaba. */
export async function verificarCodigoDeLaSesion(texto: string): Promise<ResultadoCodigo | null> {
  if (!texto.trim()) return null;
  const codigo = limpiarCodigo(texto);
  if (!codigo) return { ok: false, error: TEXTO_CODIGO_MALO };
  const ruta = codigo.tipo === "totp" ? "/two-factor/verify-totp" : "/two-factor/verify-backup-code";
  const r = await llamarAuth(ruta, { cuerpo: { code: codigo.codigo }, cabeceras: await headers() });
  if (!r.ok) return { ok: false, error: TEXTO_CODIGO_MALO };
  copiarCookies(r, await cookies());
  return { ok: true };
}
