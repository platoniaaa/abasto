import "server-only";

// La prueba de que una contraseña se eligió en este navegador (revisión del 16-12-2026). Registrarse deja una cookie con un HMAC de la
// cuenta y del hash de su contraseña; confirmar el correo la exige para conservar esa contraseña (`beforeEmailVerification`). Si el
// correo ya tenía cuenta, la cookie lleva un valor al azar: por fuera se ve igual, así no revela que la cuenta existe.
import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";

import type { Pool } from "pg";

import { CLAVES_AUTH } from "./claves_auth.generado";
import { type ConfiguracionAuth, cookiesSeguras } from "./configuracion_auth";

const SEGUNDOS_POR_HORA = 3600;

export function nombreCookieRegistro(config: ConfiguracionAuth): string {
  return `${cookiesSeguras(config.ambiente) ? "__Secure-" : ""}abasto_prueba_registro`;
}

function firma(config: ConfiguracionAuth, usuarioId: string, hash: string): string {
  return createHmac("sha256", config.secreto).update(`registro:${usuarioId}:${hash}`).digest("hex");
}

/** El hash de la contraseña de la cuenta; `null` si no tiene. */
export async function hashDeContrasena(pool: Pool, usuarioId: string): Promise<string | null> {
  const { rows } = await pool.query<{ password: string | null }>(
    'SELECT password FROM account WHERE "userId" = $1 AND "providerId" = \'credential\'',
    [usuarioId],
  );
  return rows[0]?.password ?? null;
}

/** La línea `Set-Cookie` del registro: con `usuarioId`, la prueba de su contraseña vigente; con `null`, un valor que no prueba nada. */
export async function cookieDeRegistro(pool: Pool, config: ConfiguracionAuth, usuarioId: string | null): Promise<string> {
  const hash = usuarioId === null ? null : await hashDeContrasena(pool, usuarioId);
  const valor = usuarioId === null || hash === null ? randomBytes(32).toString("hex") : firma(config, usuarioId, hash);
  const segura = cookiesSeguras(config.ambiente) ? "; Secure" : "";
  const vigencia = CLAVES_AUTH.verificacion_correo_vigencia_horas * SEGUNDOS_POR_HORA;
  return `${nombreCookieRegistro(config)}=${valor}; Max-Age=${vigencia}; Path=/api/auth; HttpOnly; SameSite=Lax${segura}`;
}

/** `true` si la contraseña vigente de la cuenta se eligió en el navegador de esta petición. */
export async function claveElegidaAqui(
  pool: Pool, config: ConfiguracionAuth, usuarioId: string, cabeceras: Headers | undefined,
): Promise<boolean> {
  const prefijo = `${nombreCookieRegistro(config)}=`;
  const valor = (cabeceras?.get("cookie") ?? "").split(";").map((p) => p.trim()).find((p) => p.startsWith(prefijo))?.slice(prefijo.length);
  if (!valor) return false;
  const hash = await hashDeContrasena(pool, usuarioId);
  if (hash === null) return false;
  const esperado = Buffer.from(firma(config, usuarioId, hash));
  const recibido = Buffer.from(valor);
  return esperado.length === recibido.length && timingSafeEqual(esperado, recibido);
}
