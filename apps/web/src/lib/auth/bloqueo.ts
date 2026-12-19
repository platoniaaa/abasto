// Bloqueo de ingreso por cuenta (06 RF-SEG-013.CA3; decisión 14.8 del plan B1). La fila de `bloqueo_ingreso` la escribe solo este
// módulo; la auditoría `sesion.bloqueo_por_intentos` la escribe el disparador de la base (Tarea 5).
import { randomUUID } from "node:crypto";

import type { Pool } from "pg";

import { CLAVES_AUTH } from "./claves_auth.generado";

/** `true` si la cuenta tiene un bloqueo vigente (`bloqueado_hasta` en el futuro). */
export async function cuentaBloqueada(pool: Pool, authUserId: string): Promise<boolean> {
  const { rows } = await pool.query("SELECT 1 FROM bloqueo_ingreso WHERE auth_user_id = $1 AND bloqueado_hasta > now()", [authUserId]);
  return rows.length > 0;
}

/**
 * Suma un intento fallido en una sola sentencia (sin carreras entre dos intentos a la vez). Un intento después de vencido el bloqueo
 * vuelve a contar desde 1; al llegar a `login_bloqueo_intentos` fija `bloqueado_hasta` en `login_bloqueo_minutos` minutos.
 */
export async function registrarIntentoFallido(
  pool: Pool,
  authUserId: string,
): Promise<{ intentos: number; bloqueadoHasta: Date | null; recienBloqueada: boolean }> {
  const { rows } = await pool.query<{ intentos: number; bloqueado_hasta: Date | null }>(
    `INSERT INTO bloqueo_ingreso AS b (auth_user_id, intentos, bloqueado_hasta)
     VALUES ($1, 1, CASE WHEN 1 >= $2 THEN now() + make_interval(mins => $3) END)
     ON CONFLICT (auth_user_id) DO UPDATE SET
         intentos = CASE WHEN b.bloqueado_hasta IS NOT NULL AND b.bloqueado_hasta <= now() THEN 1 ELSE b.intentos + 1 END,
         bloqueado_hasta = CASE
             WHEN b.bloqueado_hasta > now() THEN b.bloqueado_hasta
             WHEN (CASE WHEN b.bloqueado_hasta IS NOT NULL AND b.bloqueado_hasta <= now() THEN 1 ELSE b.intentos + 1 END) >= $2
                 THEN now() + make_interval(mins => $3)
             ELSE NULL
         END
     RETURNING intentos, bloqueado_hasta`,
    [authUserId, CLAVES_AUTH.login_bloqueo_intentos, CLAVES_AUTH.login_bloqueo_minutos],
  );
  const { intentos, bloqueado_hasta: bloqueadoHasta } = rows[0];
  return { intentos, bloqueadoHasta, recienBloqueada: intentos === CLAVES_AUTH.login_bloqueo_intentos };
}

/**
 * Los fallos con una sesión ya abierta (contraseña actual, reautenticación, código) se cuentan aparte, en `rateLimit`: así un extraño
 * que solo sabe el correo puede bloquear el ingreso, pero no las acciones de quien ya está dentro (revisión del 16-12-2026). Al revés
 * sí: llegar al tope con una sesión abierta también cierra el ingreso, como antes, y deja la misma fila de auditoría.
 */
const claveDeSesion = (authUserId: string) => `reautenticacion:${authUserId}`;
const MS_BLOQUEO = CLAVES_AUTH.login_bloqueo_minutos * 60_000;

/** `true` si los intentos fallidos con sesión abierta llegaron al tope hace menos de `login_bloqueo_minutos`. */
export async function sesionBloqueada(pool: Pool, authUserId: string): Promise<boolean> {
  const { rows } = await pool.query('SELECT 1 FROM "rateLimit" WHERE key = $1 AND count >= $2 AND "lastRequest" > $3', [
    claveDeSesion(authUserId), CLAVES_AUTH.login_bloqueo_intentos, Date.now() - MS_BLOQUEO,
  ]);
  return rows.length > 0;
}

/** Suma un fallo con sesión abierta. Vencido el bloqueo vuelve a contar desde 1; un candado por cuenta ordena dos a la vez. */
export async function registrarFalloDeSesion(pool: Pool, authUserId: string): Promise<{ intentos: number; recienBloqueada: boolean }> {
  const clave = claveDeSesion(authUserId);
  const ahora = Date.now();
  const tope = CLAVES_AUTH.login_bloqueo_intentos;
  const cliente = await pool.connect();
  try {
    await cliente.query("BEGIN");
    await cliente.query("SELECT pg_advisory_xact_lock(hashtext($1))", [clave]);
    const { rows } = await cliente.query<{ count: number; lastRequest: string }>('SELECT count, "lastRequest" FROM "rateLimit" WHERE key = $1', [clave]);
    const previo = rows[0];
    const vencido = previo !== undefined && previo.count >= tope && Number(previo.lastRequest) <= ahora - MS_BLOQUEO;
    const intentos = previo === undefined || vencido ? 1 : previo.count + 1;
    if (previo === undefined) {
      await cliente.query('INSERT INTO "rateLimit" (id, key, count, "lastRequest") VALUES ($1, $2, $3, $4)', [randomUUID(), clave, intentos, ahora]);
    } else if (intentos <= tope) {
      await cliente.query('UPDATE "rateLimit" SET count = $2, "lastRequest" = $3 WHERE key = $1', [clave, intentos, ahora]);
    }
    if (intentos === tope) {
      await cliente.query(
        `INSERT INTO bloqueo_ingreso (auth_user_id, intentos, bloqueado_hasta) VALUES ($1, $2, now() + make_interval(mins => $3))
         ON CONFLICT (auth_user_id) DO UPDATE SET intentos = EXCLUDED.intentos, bloqueado_hasta = EXCLUDED.bloqueado_hasta`,
        [authUserId, tope, CLAVES_AUTH.login_bloqueo_minutos],
      );
    }
    await cliente.query("COMMIT");
    return { intentos, recienBloqueada: intentos === tope };
  } catch (error) {
    await cliente.query("ROLLBACK");
    throw error;
  } finally {
    cliente.release();
  }
}

/** Una contraseña correcta (al entrar o con la sesión abierta), o una nueva, borran los dos contadores. */
export async function limpiarIntentos(pool: Pool, authUserId: string): Promise<void> {
  await pool.query("DELETE FROM bloqueo_ingreso WHERE auth_user_id = $1", [authUserId]);
  await pool.query('DELETE FROM "rateLimit" WHERE key = $1', [claveDeSesion(authUserId)]);
}
