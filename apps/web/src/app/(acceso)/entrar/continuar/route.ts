// Adonde vuelve Better Auth tras entrar con Google o Microsoft, y el enlace del correo de verificación: términos pendientes primero
// (/aceptar-terminos), después la invitación abierta (si es de la persona) o el mismo camino que el ingreso con contraseña (registrar
// empresa, arranque con Abastín, inicio).
//
// Con `?verificado=1` viene del enlace del correo: Better Auth ya confirmó el correo y abrió la sesión (autoSignInAfterVerification),
// así que la persona sigue de largo, en el navegador que abra el enlace, sea cual sea (quien reciba el enlace reenviado también
// entra: ver la decisión 14.21). Solo no hay sesión si el enlace ya se usó (el correo ya estaba confirmado y Better Auth no abre
// otra) o si el navegador bloquea las cookies: /entrar dice que el correo quedó confirmado. Un enlace que no sirve vuelve con
// `&error=<código>`, que /entrar explica.
import { cookies } from "next/headers";

import { codigoDeError } from "../../../../lib/auth/registro";
import { obtenerAuth } from "../../../../lib/auth/servidor";
import { seguirTrasEntrar } from "../../../../lib/entrada";

export const dynamic = "force-dynamic";

/** Segundos de la función en Vercel: cubre `PLAZO_TOTAL_MS`. */
export const maxDuration = 60;

const SIN_SESION = "/entrar?error=sesion";

/** Si la cookie trae una sesión abierta. Una falla al consultarla cuenta como que no la hay. */
async function haySesion(cookie: string): Promise<boolean> {
  if (!cookie) return false;
  try {
    return (await obtenerAuth().auth.api.getSession({ headers: new Headers({ cookie }) })) !== null;
  } catch {
    return false;
  }
}

async function destinoDe(peticion: Request, cookie: string): Promise<string> {
  const busqueda = new URL(peticion.url).searchParams;
  if (busqueda.get("verificado") === "1") {
    const error = busqueda.has("error") ? (codigoDeError(busqueda.get("error")) ?? "INVALID_TOKEN") : null;
    if (error) return `/entrar?error=${error}`;
    if (!(await haySesion(cookie))) return "/entrar?verificado=1";
  }
  const galletas = await cookies();
  return cookie ? seguirTrasEntrar(cookie, new Headers(peticion.headers), galletas) : SIN_SESION;
}

export async function GET(peticion: Request): Promise<Response> {
  const { config } = obtenerAuth();
  const destino = await destinoDe(peticion, peticion.headers.get("cookie") ?? "");
  // `destino` siempre es una ruta interna que empieza con una sola barra.
  const interno = destino.startsWith("/") && !destino.startsWith("//") ? destino : SIN_SESION;
  return new Response(null, { status: 302, headers: { Location: `${config.urlWeb}${interno}`, "Cache-Control": "no-store" } });
}
