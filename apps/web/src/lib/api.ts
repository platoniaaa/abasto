import "server-only";

// Cliente de la API de Abasto para el servidor de la web (06 RF-ARQ-005.CA2). El token EdDSA de 5 min se pide con
// `auth.api.getToken` (decisión 14.1), se manda como `Authorization: Bearer` y nunca se devuelve ni se registra.
import { APIError } from "better-auth/api";
import { cookies, headers } from "next/headers";

import { obtenerAuth } from "./auth/servidor";
import { CABECERA_SOLICITUD, nuevaSolicitud } from "./monitoreo";

export type ErrorApi = {
  codigo: string;
  mensaje: string;
  detalle?: Record<string, unknown>;
  campos?: Array<{ campo: string; codigo: string; mensaje: string }>;
  traza_id?: string;
};

export type RespuestaApi<T> =
  | { ok: true; estado: number; datos: T; cabeceras: Headers }
  | { ok: false; estado: number; error: ErrorApi; cabeceras: Headers };

export type OpcionesLlamada = {
  metodo?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  cuerpo?: unknown;
  idempotencia?: string;
  revision?: number;
  solicitudId?: string;
  /** Lo más que se espera la respuesta; vencido, la llamada lanza. Sin plazo, espera lo que dure la función. */
  plazoMs?: number;
  /** Fuerza el acceso de soporte de esta llamada (al entrar en modo soporte, antes de que la cookie llegue). */
  accesoSoporte?: string;
};

const PREFIJO_DE_RUTA = "/api/v1/";
export const CABECERA_ACCESO_SOPORTE = "X-Abasto-Acceso-Soporte";
/** La cookie (httpOnly) con el acceso de soporte en uso; solo la fija el panel del fundador al entrar en modo soporte. */
export const COOKIE_ACCESO_SOPORTE = "abasto_acceso_soporte";
const MENSAJE_SIN_SESION = "Tu sesión terminó. Vuelve a entrar.";
const MENSAJE_ERROR_INTERNO = "Algo falló de nuestro lado.";
const ESTADO_SIN_SESION = 401;
const ESTADO_SIN_CONTENIDO = 204;

function esErrorApi(valor: unknown): valor is ErrorApi {
  const candidato = valor as Partial<ErrorApi> | null;
  return typeof candidato === "object" && candidato !== null && typeof candidato.codigo === "string" && typeof candidato.mensaje === "string";
}

async function leerJson(respuesta: Response): Promise<unknown> {
  if (respuesta.status === ESTADO_SIN_CONTENIDO) return undefined;
  const texto = await respuesta.text();
  if (texto === "") return undefined;
  try {
    return JSON.parse(texto);
  } catch {
    return undefined;
  }
}

export function crearClienteApi(dependencias: {
  urlApi: string;
  obtenerToken: () => Promise<string | null>;
  fetch?: typeof fetch;
  /** El acceso de soporte del super-admin en modo soporte (01 RF-ADM-041): va como `X-Abasto-Acceso-Soporte`. */
  accesoSoporte?: string | null;
}): <T>(ruta: string, opciones?: OpcionesLlamada) => Promise<RespuestaApi<T>> {
  const llamarFetch = dependencias.fetch ?? fetch;
  return async function llamar<T>(ruta: string, opciones: OpcionesLlamada = {}): Promise<RespuestaApi<T>> {
    if (!ruta.startsWith(PREFIJO_DE_RUTA)) throw new Error("La ruta de la API debe empezar con /api/v1/");
    const token = await dependencias.obtenerToken();
    if (token === null) {
      return { ok: false, estado: ESTADO_SIN_SESION, error: { codigo: "NO_AUTENTICADO", mensaje: MENSAJE_SIN_SESION }, cabeceras: new Headers() };
    }
    const cabeceras = new Headers({
      Authorization: `Bearer ${token}`,
      Accept: "application/json",
      [CABECERA_SOLICITUD]: opciones.solicitudId ?? nuevaSolicitud(),
    });
    const acceso = opciones.accesoSoporte ?? dependencias.accesoSoporte;
    if (acceso) cabeceras.set(CABECERA_ACCESO_SOPORTE, acceso);
    if (opciones.idempotencia !== undefined) cabeceras.set("Idempotency-Key", opciones.idempotencia);
    if (opciones.revision !== undefined) cabeceras.set("If-Match", `"${opciones.revision}"`); // la forma de ETag de la Tarea 9
    const init: RequestInit = { method: opciones.metodo ?? "GET", headers: cabeceras, cache: "no-store" };
    if (opciones.plazoMs !== undefined) init.signal = AbortSignal.timeout(opciones.plazoMs);
    if (opciones.cuerpo !== undefined) {
      cabeceras.set("Content-Type", "application/json");
      init.body = JSON.stringify(opciones.cuerpo);
    }
    const respuesta = await llamarFetch(`${dependencias.urlApi}${ruta}`, init);
    const cuerpo = await leerJson(respuesta);
    if (respuesta.ok) return { ok: true, estado: respuesta.status, datos: cuerpo as T, cabeceras: respuesta.headers };
    const error = (cuerpo as { error?: unknown } | undefined)?.error;
    return {
      ok: false,
      estado: respuesta.status,
      error: esErrorApi(error) ? error : { codigo: "ERROR_INTERNO", mensaje: MENSAJE_ERROR_INTERNO },
      cabeceras: respuesta.headers,
    };
  };
}

/** Llama a la API como la persona de la petición en curso. La usan las pantallas de las Tareas 15 a 17. */
export async function llamarApi<T>(ruta: string, opciones?: OpcionesLlamada): Promise<RespuestaApi<T>> {
  const { auth, config } = obtenerAuth();
  const cabecerasDePeticion = await headers();
  const llamar = crearClienteApi({
    urlApi: config.urlApi,
    accesoSoporte: (await cookies()).get(COOKIE_ACCESO_SOPORTE)?.value ?? null,
    obtenerToken: async () => {
      try {
        return (await auth.api.getToken({ headers: cabecerasDePeticion })).token;
      } catch (error) {
        // Sin sesión válida `sessionMiddleware` lanza APIError UNAUTHORIZED: la API no se llama. Cualquier otra falla
        // (Postgres caído, pool agotado, jwks que no descifra) se relanza para que llegue al monitoreo y no parezca sesión vencida.
        if (error instanceof APIError && error.status === "UNAUTHORIZED") return null;
        throw error;
      }
    },
  });
  return llamar<T>(ruta, opciones);
}

/** Lo más que una página pública espera a la API: en el plan gratis de Render, dormida, tarda más de 30 segundos en despertar. */
export const PLAZO_PUBLICO_MS = 2000;
/** Cada cuánto se refrescan los datos públicos guardados. Entre medio, y mientras la API despierta, se muestran los últimos. */
export const REFRESCO_PUBLICO_S = 300;

/**
 * Las rutas públicas de la API (hoy solo `GET /api/v1/precios`): sin sesión ni cabeceras de la persona, así que la respuesta es igual
 * para todos y se puede guardar. `null` si no hay nada guardado y la API no responde en el plazo: la página se arma sin esos datos.
 */
export async function llamarApiPublica<T>(ruta: "/api/v1/precios", plazoMs = PLAZO_PUBLICO_MS): Promise<T | null> {
  try {
    const { config } = obtenerAuth();
    const respuesta = await fetch(`${config.urlApi}${ruta}`, {
      headers: { Accept: "application/json" },
      next: { revalidate: REFRESCO_PUBLICO_S },
      signal: AbortSignal.timeout(plazoMs),
    });
    return respuesta.ok ? ((await respuesta.json()) as T) : null;
  } catch {
    return null;
  }
}
