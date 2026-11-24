import "server-only";

import { cookies, headers } from "next/headers";

import { cookieDe } from "../entrada";
import { copiarCookies, llamarAuth } from "./manejador";
import { obtenerAuth } from "./servidor";
import { sesionActual } from "./sesion";

/** Si la cuenta tiene contraseña: quien entra solo con Google o Microsoft no la tiene. */
export async function tieneContrasena(authUserId: string): Promise<boolean> {
  const { rows } = await obtenerAuth().dependencias.pool.query('SELECT 1 FROM account WHERE "userId" = $1 AND "providerId" = $2', [
    authUserId,
    "credential",
  ]);
  return rows.length > 0;
}

export type ResultadoCambio = { ok: true; entrarDeNuevo: boolean } | { ok: false; error: string };

type CuerpoDeError = { error?: { mensaje?: string; campos?: { mensaje: string }[] } } | null;
const ESTADO_VALIDACION = 422;

/**
 * Cambia la contraseña dando la actual (01 RF-PLAT-006.CA3 y CA4). Better Auth cierra todas las sesiones y abre una nueva, que no
 * trae la empresa activa: se vuelve a fijar. Tampoco trae el código de la segunda clave: quien la tiene entra de nuevo con él.
 */
export async function cambiarContrasenaPropia(actual: string, nueva: string): Promise<ResultadoCambio> {
  const sesion = await sesionActual();
  if (!sesion) return { ok: false, error: "Tu sesión terminó. Vuelve a entrar." };
  const cabeceras = new Headers(await headers());
  const r = await llamarAuth("/change-password", { cuerpo: { currentPassword: actual, newPassword: nueva }, cabeceras });
  if (!r.ok) {
    const cuerpo = (await r.json().catch(() => null)) as CuerpoDeError;
    const campo = cuerpo?.error?.campos?.[0]?.mensaje;
    if (campo) return { ok: false, error: campo };
    if (r.status === ESTADO_VALIDACION) return { ok: false, error: "Tu contraseña actual no es correcta." };
    return { ok: false, error: cuerpo?.error?.mensaje ?? "No pudimos cambiar tu contraseña. Prueba de nuevo." };
  }
  const galletas = await cookies();
  copiarCookies(r, galletas);
  const conCookie = new Headers(cabeceras);
  conCookie.set("cookie", cookieDe(r));
  if (!sesion.segundaClave) {
    if (sesion.empresaActivaId === null) return { ok: true, entrarDeNuevo: false };
    const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: sesion.empresaActivaId }, cabeceras: conCookie });
    if (activa.ok) {
      copiarCookies(activa, galletas);
      return { ok: true, entrarDeNuevo: false };
    }
  }
  copiarCookies(await llamarAuth("/sign-out", { cuerpo: {}, cabeceras: conCookie }), galletas);
  return { ok: true, entrarDeNuevo: true };
}

/** Después de eliminar la cuenta: la sesión ya no existe, pero la cookie sigue en el navegador. */
export async function borrarCookieDeSesion(): Promise<void> {
  copiarCookies(await llamarAuth("/sign-out", { cuerpo: {}, cabeceras: new Headers(await headers()) }), await cookies());
}
