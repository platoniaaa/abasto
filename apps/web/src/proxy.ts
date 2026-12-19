// Proxy de Next.js 16 (el antiguo `middleware.ts`): corre antes de cada petición de página.
// Pone el código de la solicitud y las cabeceras de seguridad con el nonce de la petición.

import { type NextRequest, NextResponse } from "next/server";

import { NOMBRE_AVISO, sinAvisosAjenos } from "./lib/avisos_ajenos";
import { CABECERA_SOLICITUD, nuevaSolicitud, origenDeEnvio } from "./lib/monitoreo";
import { cabecerasSeguridad } from "./lib/seguridad";
import { CABECERA_RUTA } from "./lib/volver_a";

export function proxy(peticion: NextRequest): NextResponse {
  // Siempre un código nuevo: la web lo genera (06 RF-OPS-004.CA2) y no confía en el que traiga el navegador.
  const solicitud = nuevaSolicitud();
  // El nonce es base64 de un UUID, distinto en cada petición, como indica la guía de CSP de Next.js.
  const nonce = btoa(crypto.randomUUID());
  // Se lee `process.env` completo, no `process.env.NEXT_PUBLIC_…`, para que valga el DSN del arranque y no el de la construcción.
  const entorno: Record<string, string | undefined> = process.env;
  const origen = origenDeEnvio(entorno.NEXT_PUBLIC_SENTRY_DSN);
  const seguridad = cabecerasSeguridad({ nonce, origenesConexion: origen ? [origen] : [] });

  // Next.js toma el nonce de la política que viaja en la petición y se lo pone a sus guiones.
  const cabecerasPeticion = new Headers(peticion.headers);
  cabecerasPeticion.set(CABECERA_SOLICITUD, solicitud);
  cabecerasPeticion.set("Content-Security-Policy", seguridad["Content-Security-Policy"]);
  // La ruta pedida (sin consulta): el marco la usa para llevar a la persona al enlace del correo después de entrar.
  cabecerasPeticion.set(CABECERA_RUTA, peticion.nextUrl.pathname);

  // Revisión #36: un enlace de afuera no pone textos propios como aviso de Abasto; se vuelve a pedir la página sin ellos.
  const limpia = peticion.method === "GET" ? sinAvisosAjenos(peticion.nextUrl, peticion.headers) : null;
  const respuesta = limpia ? NextResponse.redirect(limpia, 303) : NextResponse.next({ request: { headers: cabecerasPeticion } });
  respuesta.headers.set(CABECERA_SOLICITUD, solicitud);
  // Cuarta vuelta (T45): el aviso que deja una acción se ve una vez. La página lo lee de esta petición y la respuesta lo borra:
  // en un computador compartido, quien abre la página después no ve el error ni los datos de la persona anterior.
  // Va como cabecera a mano: `respuesta.cookies.delete` también se la quita a la página de esta misma petición (Next.js junta
  // `x-middleware-set-cookie` con las cookies que lee la página), y el aviso no se vería nunca.
  if (!limpia && peticion.method === "GET" && peticion.cookies.has(NOMBRE_AVISO)) {
    respuesta.headers.append("Set-Cookie", `${NOMBRE_AVISO}=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT; HttpOnly; SameSite=Lax`);
  }
  for (const [nombre, valor] of Object.entries(seguridad)) respuesta.headers.set(nombre, valor);
  return respuesta;
}

export const config = {
  matcher: [
    {
      // Todo salvo los archivos estáticos (sus cabeceras de seguridad salen de `headers()` en next.config.ts), y sin las precargas de `next/link`, que no llevan nonce (guía de CSP de Next.js).
      source: "/((?!_next/static|_next/image|favicon.ico).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
