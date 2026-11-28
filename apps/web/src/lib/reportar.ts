import "server-only";

import * as Sentry from "@sentry/nextjs";
import { headers } from "next/headers";

import { solicitudDeCabeceras } from "./monitoreo";

/** Manda al monitoreo un error que la web atrapó para seguir: los que no atrapa los manda `onRequestError`, con la misma etiqueta. */
export async function reportarError(error: unknown): Promise<void> {
  // Reportar un error nunca causa otro (06 RF-ARQ-001.CA6): ni el SDK ni la lectura de las cabeceras detienen la pantalla.
  try {
    const solicitud = solicitudDeCabeceras(Object.fromEntries(await headers()));
    Sentry.captureException(error, { tags: solicitud ? { solicitud_id: solicitud } : {} });
  } catch {
    // Sin monitoreo, la web sigue funcionando.
  }
}

/** Para `.catch`: manda la falla al monitoreo y sigue sin respuesta. */
export async function reportarYSeguir(error: unknown): Promise<null> {
  await reportarError(error);
  return null;
}
