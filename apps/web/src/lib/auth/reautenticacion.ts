import "server-only";

// Reautenticación con la contraseña (D15, 06 RF-ARQ-005.CA1): reemplaza al segundo factor de la versión 1 (C3). Se verifica en el
// servidor de la web con `auth.api.verifyPassword` (sin ruta HTTP, decisión 14.1) y deja la hora en `session.reautenticado_en`,
// que viaja en el token como `reauth_en`.
import { isAPIError } from "better-auth/api";
import type { Pool } from "pg";

import { cuentaBloqueada, limpiarIntentos, registrarIntentoFallido } from "./bloqueo";
import type { AuthAbasto } from "./servidor";

export type ResultadoReautenticacion =
  | { ok: true; reautenticadoEn: Date }
  | { ok: false; motivo: "sin_sesion" | "contrasena_incorrecta" | "sin_contrasena" | "bloqueada" };

export type OpcionesReautenticacion = {
  /** Se llama una vez cuando la contraseña errada deja la cuenta recién bloqueada (para avisar por correo, decisión 14.8). */
  alBloquear?: (correo: string) => Promise<void>;
};

export async function reautenticarConCabeceras(
  auth: AuthAbasto,
  pool: Pool,
  cabeceras: Headers,
  contrasena: string,
  opciones: OpcionesReautenticacion = {},
): Promise<ResultadoReautenticacion> {
  const datos = await auth.api.getSession({ headers: cabeceras });
  if (!datos) return { ok: false, motivo: "sin_sesion" };
  const { user, session } = datos;
  if (await cuentaBloqueada(pool, user.id)) return { ok: false, motivo: "bloqueada" };
  // Una cuenta solo con Google no tiene contraseña: la Tarea 17 le ofrece volver a entrar con Google.
  const credencial = await pool.query('SELECT 1 FROM account WHERE "userId" = $1 AND "providerId" = \'credential\'', [user.id]);
  if (credencial.rows.length === 0) return { ok: false, motivo: "sin_contrasena" };
  try {
    await auth.api.verifyPassword({ body: { password: contrasena }, headers: cabeceras });
  } catch (error) {
    if (!isAPIError(error) || (error.body as { code?: string } | undefined)?.code !== "INVALID_PASSWORD") throw error;
    // 14.8: una contraseña errada de la reautenticación también suma, para que una sesión robada no pueda adivinarla.
    const intento = await registrarIntentoFallido(pool, user.id);
    if (intento.recienBloqueada && opciones.alBloquear) await opciones.alBloquear(user.email);
    return { ok: false, motivo: "contrasena_incorrecta" };
  }
  const { rows } = await pool.query<{ reautenticado_en: Date }>(
    "UPDATE session SET reautenticado_en = now() WHERE id = $1 RETURNING reautenticado_en",
    [session.id],
  );
  await limpiarIntentos(pool, user.id);
  return { ok: true, reautenticadoEn: rows[0].reautenticado_en };
}
