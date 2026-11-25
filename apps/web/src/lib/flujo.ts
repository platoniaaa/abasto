import "server-only";

// Lo común de las pantallas del prototipo del flujo de compra.
import { cookies, headers } from "next/headers";

import { CABECERA_ACCESO_SOPORTE, COOKIE_ACCESO_SOPORTE } from "./api";

import { obtenerAuth } from "./auth/servidor";

export const clp = (n: number) => `$${Math.round(n).toLocaleString("es-CL")}`;
export const num = (n: number | null, decimales = 2) => (n === null ? "—" : n.toLocaleString("es-CL", { maximumFractionDigits: decimales }));

/** Llama a la API y devuelve la respuesta sin interpretar: para subir y bajar archivos. `null` si no hay sesión. */
export async function llamarApiCruda(
  ruta: string,
  init: { metodo: "GET" | "POST"; cuerpo?: ArrayBuffer | string; tipo?: string; senal?: AbortSignal } = { metodo: "GET" },
): Promise<Response | null> {
  const { auth, config } = obtenerAuth();
  let token: string;
  try {
    token = (await auth.api.getToken({ headers: await headers() })).token;
  } catch {
    return null;
  }
  const acceso = (await cookies()).get(COOKIE_ACCESO_SOPORTE)?.value;
  return fetch(`${config.urlApi}/api/v1/${ruta}`, {
    method: init.metodo,
    headers: {
      Authorization: `Bearer ${token}`,
      ...(acceso ? { [CABECERA_ACCESO_SOPORTE]: acceso } : {}),
      ...(init.tipo ? { "Content-Type": init.tipo } : {}),
    },
    body: init.cuerpo,
    cache: "no-store",
    signal: init.senal,
  });
}
