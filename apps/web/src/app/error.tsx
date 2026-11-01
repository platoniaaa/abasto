"use client";

import * as Sentry from "@sentry/nextjs";
import { useEffect, useSyncExternalStore } from "react";

import { leerSolicitud, mensajeError } from "../lib/monitoreo";

const sinSuscripcion = () => () => {};

function tieneDigest(error: unknown): boolean {
  return typeof error === "object" && error !== null && "digest" in error;
}

export default function ErrorDePantalla({ error, retry }: { error: unknown; retry: () => void }) {
  // El código sale de la `<meta>` que publicó `layout.tsx`. En el servidor no hay documento, y el valor del
  // navegador se toma después de hidratar, para que ambos HTML coincidan.
  const solicitud = useSyncExternalStore(
    sinSuscripcion,
    () => leerSolicitud(document) ?? "",
    () => "",
  );

  // El evento sale con la etiqueta `solicitud_id` de la misma `<meta>` (`etiquetarSolicitud`), así que la persona
  // y quien revisa el monitoreo ven el mismo código. Un error con `digest` viene del servidor, que ya lo reportó
  // (`onRequestError`), y no se reporta de nuevo.
  useEffect(() => {
    if (!tieneDigest(error)) Sentry.captureException(error);
  }, [error]);

  return (
    <>
      <h1>Algo salió mal</h1>
      <p role="alert">{solicitud ? mensajeError(solicitud) : "Algo falló de nuestro lado."}</p>
      <button type="button" onClick={() => retry()}>
        Intentar de nuevo
      </button>
    </>
  );
}
