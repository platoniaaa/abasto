// Monitoreo de errores y código de referencia de cada solicitud (06 RF-OPS-003 y RF-OPS-004).
//
// Este módulo solo importa tipos de Sentry: lo cargan el proxy y las pruebas, que no deben arrastrar el SDK.

import type { ErrorEvent } from "@sentry/nextjs";

import type { Ambiente } from "./ambiente";

/** Cabecera que lleva el código de la solicitud desde la web hasta la API y los trabajos (06 RF-OPS-004.CA2). */
export const CABECERA_SOLICITUD = "X-Abasto-Solicitud";

/** `<meta>` con que `layout.tsx` publica el código de la solicitud en curso; lo leen `error.tsx` y `etiquetarSolicitud`. */
export const META_SOLICITUD = "abasto-solicitud";

/** Muestreo de trazas: 10 % en producción y 100 % en el resto (06 RF-OPS-003.CA3, [PROPUESTA]). */
const TASA_TRAZAS_PRODUCCION = 0.1;
const TASA_TRAZAS_OTROS_AMBIENTES = 1;

const FORMA_SOLICITUD = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

/**
 * Código de la solicitud que el proxy puso en la petición, para etiquetar los errores del servidor, que no tienen
 * documento. `null` si falta o no es un UUID versión 4. Next.js entrega los nombres de las cabeceras en minúsculas.
 */
export function solicitudDeCabeceras(cabeceras: Record<string, string | string[] | undefined>): string | null {
  const valor = cabeceras[CABECERA_SOLICITUD.toLowerCase()];
  const codigo = Array.isArray(valor) ? valor[0] : valor;
  return codigo !== undefined && FORMA_SOLICITUD.test(codigo) ? codigo : null;
}

/** Código nuevo para una solicitud: un UUID versión 4. */
export function nuevaSolicitud(): string {
  return crypto.randomUUID();
}

/** Mensaje que ve la persona cuando una pantalla falla (06 RF-OPS-003.CA4). */
export function mensajeError(solicitudId: string): string {
  return `Algo falló de nuestro lado. Código de referencia: ${solicitudId}.`;
}

/** Código de la solicitud que el servidor publicó en el documento, o `null` si no hay. */
export function leerSolicitud(documento: ParentNode): string | null {
  const codigo = documento.querySelector<HTMLMetaElement>(`meta[name="${META_SOLICITUD}"]`)?.content;
  return codigo ? codigo : null;
}

function esNodoPadre(candidato: unknown): candidato is ParentNode {
  return typeof candidato === "object" && candidato !== null && typeof (candidato as ParentNode).querySelector === "function";
}

/**
 * `beforeSend` del monitoreo: fija la etiqueta `solicitud_id` con el código que muestra la pantalla, para que
 * la persona y quien revisa el evento hablen del mismo código. Sentry llama a `beforeSend(evento, pista)`: si el
 * segundo argumento no es un documento, se usa el del navegador, y en el servidor, que no tiene documento, el
 * evento pasa sin cambios.
 */
export function etiquetarSolicitud(evento: ErrorEvent, documento?: unknown): ErrorEvent {
  const donde = esNodoPadre(documento) ? documento : typeof document === "undefined" ? undefined : document;
  const solicitud = donde ? leerSolicitud(donde) : null;
  if (solicitud) evento.tags = { ...evento.tags, solicitud_id: solicitud };
  return evento;
}

/** Origen al que el SDK envía los eventos de un DSN, que `connect-src` debe permitir. `null` si el DSN falta o no es válido. */
export function origenDeEnvio(dsn: string | null | undefined): string | null {
  if (!dsn) return null;
  try {
    const direccion = new URL(dsn);
    return ["http:", "https:"].includes(direccion.protocol) ? direccion.origin : null;
  } catch {
    return null;
  }
}

/**
 * Opciones de `Sentry.init` para la web, o `null` si no hay DSN (en local y en CI no se envía nada).
 *
 * Sin datos personales ni comerciales (06 RF-OPS-003.CA2): `sendDefaultPii` apaga el envío en las versiones del SDK
 * que lo leen, y `dataCollection` hace lo mismo en la 11, donde `sendDefaultPii` ya no existe y el SDK recoge
 * cookies, cabeceras, cuerpos y variables locales si no se le dice lo contrario. Sin grabación de sesiones
 * (RF-OPS-003.CA3): las tasas de `replays*` van en 0 y la web no incluye la integración de grabación.
 */
export function opcionesSentryWeb(ambiente: Ambiente, dsn: string | null, version: string): Record<string, unknown> | null {
  if (dsn === null) return null;
  return {
    dsn,
    environment: ambiente,
    release: version,
    sendDefaultPii: false,
    dataCollection: {
      userInfo: false,
      cookies: false,
      httpHeaders: false,
      httpBodies: [],
      urlQueryParams: false,
      graphQL: { document: false, variables: false },
      genAI: { inputs: false, outputs: false },
      databaseQueryData: false,
      queues: false,
      stackFrameVariables: false,
    },
    tracesSampleRate: ambiente === "produccion" ? TASA_TRAZAS_PRODUCCION : TASA_TRAZAS_OTROS_AMBIENTES,
    replaysSessionSampleRate: 0,
    replaysOnErrorSampleRate: 0,
    beforeSend: etiquetarSolicitud,
  };
}
