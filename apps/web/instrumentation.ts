// Monitoreo del servidor de la web (06 RF-OPS-003.CA1). Next.js llama a `register` una vez, al arrancar.

import * as Sentry from "@sentry/nextjs";
import type { Instrumentation } from "next";

import { leerConfiguracionWeb } from "./src/lib/configuracion";
import { opcionesSentryWeb, peticionSinDatos, solicitudDeCabeceras } from "./src/lib/monitoreo";

export function register(): void {
  // Sin configuración, la web no arranca (06 RF-SEG-014.CA4).
  const configuracion = leerConfiguracionWeb(process.env);
  const opciones = opcionesSentryWeb(configuracion.ambiente, configuracion.sentryDsn, configuracion.version);
  if (!opciones) return;
  // Un monitoreo que no inicia no detiene la web (06 RF-ARQ-001.CA6, como la API). El aviso lleva solo el tipo del
  // error: su texto podría traer un dato.
  try {
    Sentry.init(opciones);
  } catch (error) {
    console.warn(`El monitoreo no inició (${error instanceof Error ? error.name : typeof error}); la web sigue sin él.`);
  }
}

// Los errores de los componentes de servidor llegan aquí y no pasan por el documento, así que el código de la
// solicitud se toma de la cabecera que puso el proxy: es el mismo que la persona ve en pantalla (06 RF-OPS-003.CA4).
export const onRequestError: Instrumentation.onRequestError = (error, request, context) => {
  // Enviar un error nunca causa otro.
  try {
    const solicitud = solicitudDeCabeceras(request.headers);
    Sentry.withScope((scope) => {
      if (solicitud) scope.setTag("solicitud_id", solicitud);
      Sentry.captureRequestError(error, peticionSinDatos(request), context);
    });
  } catch {
    // Sin monitoreo, la web sigue funcionando.
  }
};
