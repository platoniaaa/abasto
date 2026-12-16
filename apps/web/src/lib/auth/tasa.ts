// Límites de tasa de las rutas de cuenta (06 RF-SEG-017.CA1; decisiones 14.6 y 14.7 del plan B1). Las reglas por IP las aplica Better Auth
// con su almacenamiento en la base; el contador por destinatario de los correos de cuenta vive en la misma tabla `rateLimit`.
import { createHash, randomUUID } from "node:crypto";

import type { Pool } from "pg";

import { CLAVES_AUTH } from "./claves_auth.generado";

/** La tabla de 06 RF-SEG-017 sin la fila de 2FA (C3). La ventana va en segundos. */
export const REGLAS_TASA_BETTER_AUTH = {
  "/sign-in/email": { window: 60, max: 5 },
  "/sign-up/email": { window: 3600, max: 5 },
  "/request-password-reset": { window: 3600, max: 3 },
  // No es una ruta: es el tope del aviso de bloqueo. Está aquí porque Better Auth borra de `rateLimit` lo más viejo que la ventana más
  // larga que conoce; con solo las de 1 hora, el contador de 24 horas se borraba antes de tiempo.
  "/aviso-de-bloqueo": { window: 86_400, max: 3 },
} as const;

export const VENTANA_CORREO_CUENTA_SEGUNDOS = 3600;

/** El aviso de bloqueo: 3 por día y por cuenta. Quien repite claves malas no puede llenarle el buzón ni gastar el cupo de correos. */
const AVISO_BLOQUEO = REGLAS_TASA_BETTER_AUTH["/aviso-de-bloqueo"];

export type ClaseCorreoCuenta = "correo-cuenta" | "correo-recuperacion" | "correo-bloqueo";

const MILISEGUNDOS_POR_SEGUNDO = 1000;

/** `<clase>:<sha256 hex de lower(trim(correo))>`: ningún correo en claro en la base. */
export function claveCorreoCuenta(clase: ClaseCorreoCuenta, correo: string): string {
  return `${clase}:${createHash("sha256").update(correo.trim().toLowerCase()).digest("hex")}`;
}

function maximoDe(clase: ClaseCorreoCuenta): number {
  if (clase === "correo-bloqueo") return AVISO_BLOQUEO.max;
  return clase === "correo-cuenta"
    ? CLAVES_AUTH.tasa_correo_cuenta_por_destinatario_hora
    : REGLAS_TASA_BETTER_AUTH["/request-password-reset"].max;
}

/**
 * Cuenta el intento y dice si cabe en la ventana fija (1 h; 24 h para el aviso de bloqueo). Cuenta siempre, quepa o no (el contador de la base muestra cuántas
 * veces se pidió); un candado de transacción por clave evita que dos peticiones a la vez se pasen del límite.
 */
export async function puedeEnviarCorreoCuenta(pool: Pool, clase: ClaseCorreoCuenta, correo: string, ahora: Date = new Date()): Promise<boolean> {
  const clave = claveCorreoCuenta(clase, correo);
  const instante = ahora.getTime();
  const ventana = clase === "correo-bloqueo" ? AVISO_BLOQUEO.window : VENTANA_CORREO_CUENTA_SEGUNDOS;
  const cliente = await pool.connect();
  try {
    await cliente.query("BEGIN");
    await cliente.query("SELECT pg_advisory_xact_lock(hashtext($1))", [clave]);
    const { rows } = await cliente.query<{ count: number; lastRequest: string }>(
      'SELECT count, "lastRequest" FROM "rateLimit" WHERE key = $1',
      [clave],
    );
    let cuenta: number;
    if (rows.length === 0) {
      cuenta = 1;
      await cliente.query('INSERT INTO "rateLimit" (id, key, count, "lastRequest") VALUES ($1, $2, $3, $4)', [randomUUID(), clave, cuenta, instante]);
    } else if (instante - Number(rows[0].lastRequest) >= ventana * MILISEGUNDOS_POR_SEGUNDO) {
      cuenta = 1;
      await cliente.query('UPDATE "rateLimit" SET count = $2, "lastRequest" = $3 WHERE key = $1', [clave, cuenta, instante]);
    } else {
      cuenta = rows[0].count + 1;
      await cliente.query('UPDATE "rateLimit" SET count = $2 WHERE key = $1', [clave, cuenta]);
    }
    await cliente.query("COMMIT");
    return cuenta <= maximoDe(clase);
  } catch (error) {
    await cliente.query("ROLLBACK");
    throw error;
  } finally {
    cliente.release();
  }
}
