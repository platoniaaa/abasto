import "server-only";

import { cookies, headers } from "next/headers";

import { cookieDe } from "../entrada";
import { CLAVES_AUTH } from "./claves_auth.generado";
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

/** La respuesta a una contraseña que no pasa. No dice si la cuenta está bloqueada (14.8), pero sí qué hacer si lo está. */
export const TEXTO_ESPERAR = `Si fallaste varias veces seguidas, espera ${CLAVES_AUTH.login_bloqueo_minutos} minutos: mientras tanto tampoco sirve la correcta.`;

/** Cierra la sesión de `cabeceras` y limpia su cookie. Si falla, no cambia el resultado de lo que ya se hizo. */
async function cerrarSesion(cabeceras: Headers): Promise<void> {
  try {
    copiarCookies(await llamarAuth("/sign-out", { cuerpo: {}, cabeceras }), await cookies());
  } catch (error) {
    console.error(`auth: no se pudo cerrar la sesión (${error instanceof Error ? error.name : "desconocido"})`);
  }
}

export type ResultadoCambio = { ok: true; entrarDeNuevo: boolean } | { ok: false; error: string };

type CuerpoDeError = { error?: { mensaje?: string; campos?: { mensaje: string }[] } } | null;
const ESTADO_VALIDACION = 422;

/**
 * Cambia la contraseña dando la actual (01 RF-PLAT-006.CA3 y CA4). Better Auth cierra todas las sesiones y abre una nueva, que no
 * trae la empresa activa: se vuelve a fijar. Tampoco trae el código de la segunda clave: para quien la tiene nace vencida
 * (`servidor.ts`), su cookie no llega al navegador y la persona entra de nuevo con el código.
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
    if (r.status === ESTADO_VALIDACION) return { ok: false, error: `Tu contraseña actual no es correcta. ${TEXTO_ESPERAR}` };
    return { ok: false, error: cuerpo?.error?.mensaje ?? "No pudimos cambiar tu contraseña. Prueba de nuevo." };
  }
  const conCookie = new Headers(cabeceras);
  conCookie.set("cookie", cookieDe(r));
  if (!sesion.segundaClave) {
    const galletas = await cookies();
    copiarCookies(r, galletas);
    if (sesion.empresaActivaId === null) return { ok: true, entrarDeNuevo: false };
    const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: sesion.empresaActivaId }, cabeceras: conCookie });
    if (activa.ok) {
      copiarCookies(activa, galletas);
      return { ok: true, entrarDeNuevo: false };
    }
  }
  await cerrarSesion(conCookie);
  return { ok: true, entrarDeNuevo: true };
}

/** Después de eliminar la cuenta: la sesión ya no existe, pero la cookie sigue en el navegador. */
export async function borrarCookieDeSesion(): Promise<void> {
  await cerrarSesion(new Headers(await headers()));
}

/** Cómo prueba su identidad la persona para eliminar su cuenta: lo mismo que exige la API. */
export async function metodoDeBaja(sesion: { authUserId: string; segundaClave: boolean }): Promise<"codigo" | "contrasena" | "proveedor"> {
  if (sesion.segundaClave) return "codigo";
  return (await tieneContrasena(sesion.authUserId)) ? "contrasena" : "proveedor";
}
