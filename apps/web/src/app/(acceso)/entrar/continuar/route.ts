// Adonde vuelve Better Auth tras entrar con Google o Microsoft: términos pendientes primero (/aceptar-terminos), después la invitación
// abierta o el mismo camino que el ingreso con contraseña (registrar empresa, arranque con Abastín, inicio).
import { cookies } from "next/headers";

import { obtenerAuth } from "../../../../lib/auth/servidor";
import { seguirTrasEntrar } from "../../../../lib/entrada";
import { COOKIE_INVITACION, destinoDeInvitacion } from "../../../../lib/invitacion";

export const dynamic = "force-dynamic";

export async function GET(peticion: Request): Promise<Response> {
  const { config } = obtenerAuth();
  const cookie = peticion.headers.get("cookie") ?? "";
  const galletas = await cookies();
  const invitacion = destinoDeInvitacion(galletas.get(COOKIE_INVITACION)?.value);
  const destino = cookie ? await seguirTrasEntrar(cookie, new Headers(peticion.headers), galletas, invitacion) : "/entrar?error=sesion";
  // `destino` siempre es una ruta interna que empieza con una sola barra.
  const interno = destino.startsWith("/") && !destino.startsWith("//") ? destino : "/entrar?error=sesion";
  return new Response(null, { status: 302, headers: { Location: `${config.urlWeb}${interno}`, "Cache-Control": "no-store" } });
}
