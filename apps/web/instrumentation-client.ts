// Monitoreo del navegador (06 RF-OPS-003.CA1). Next.js ejecuta este archivo antes de hidratar la pantalla.

import * as Sentry from "@sentry/nextjs";

import { leerConfiguracionDocumento } from "./src/lib/configuracion";
import { opcionesSentryWeb } from "./src/lib/monitoreo";

/** Devuelve `false` si el documento aún no trae la configuración que publica `layout.tsx`. */
function iniciarMonitoreo(): boolean {
  const configuracion = leerConfiguracionDocumento(document);
  if (configuracion === null) return false;
  const opciones = opcionesSentryWeb(configuracion.ambiente, configuracion.sentryDsn, configuracion.version);
  if (opciones) Sentry.init(opciones as Parameters<typeof Sentry.init>[0]);
  return true;
}

// Un fallo del monitoreo nunca debe romper la pantalla.
try {
  if (!iniciarMonitoreo()) {
    // El documento aún no trae la configuración: o se está recibiendo, o el servidor falló antes de enviar el
    // diseño y el navegador lo dibuja por su cuenta. En ambos casos la `<meta>` aparece después.
    const observador = new MutationObserver(() => {
      try {
        if (iniciarMonitoreo()) observador.disconnect();
      } catch {
        observador.disconnect();
      }
    });
    observador.observe(document.documentElement, { childList: true, subtree: true });
  }
} catch {
  // Sin monitoreo, la web sigue funcionando.
}

export const onRouterTransitionStart = Sentry.captureRouterTransitionStart;
