// Configuración de la web, leída del entorno. La web no arranca sin ella (06 RF-SEG-014.CA4).

import { AMBIENTES, type Ambiente, esAmbiente } from "./ambiente";

export type ConfiguracionWeb = {
  ambiente: Ambiente;
  version: string;
  sentryDsn: string | null;
};

type Entorno = Record<string, string | undefined>;

function valor(entorno: Entorno, nombre: string): string | undefined {
  const texto = entorno[nombre]?.trim();
  return texto ? texto : undefined;
}

function exigir(entorno: Entorno, nombre: string): string {
  const texto = valor(entorno, nombre);
  if (texto === undefined) throw new Error(`Falta la variable de entorno ${nombre}`);
  return texto;
}

function esDireccionHttp(texto: string): boolean {
  try {
    return ["http:", "https:"].includes(new URL(texto).protocol);
  } catch {
    return false;
  }
}

/**
 * Lee la configuración de la web. La versión sale de `ABASTO_VERSION` o, si falta, de `VERCEL_GIT_COMMIT_SHA`.
 * El DSN de Sentry es opcional: sin él, la web no envía errores al monitoreo. Los mensajes de error nunca
 * incluyen el valor de una variable.
 */
export function leerConfiguracionWeb(entorno: Entorno): ConfiguracionWeb {
  const ambiente = exigir(entorno, "ABASTO_AMBIENTE");
  if (!esAmbiente(ambiente)) {
    throw new Error(`La variable de entorno ABASTO_AMBIENTE debe ser ${AMBIENTES.slice(0, -1).join(", ")} o ${AMBIENTES.at(-1)}`);
  }
  // `local` abre /entrar-local, /dev y el correo de mentira: en Vercel (pruebas o producción) nunca puede quedar así.
  if (ambiente === "local" && valor(entorno, "VERCEL") !== undefined) throw new Error("ABASTO_AMBIENTE=local no se puede usar en Vercel");
  const version = valor(entorno, "ABASTO_VERSION") ?? valor(entorno, "VERCEL_GIT_COMMIT_SHA");
  if (version === undefined) throw new Error("Falta la variable de entorno ABASTO_VERSION");
  const sentryDsn = valor(entorno, "NEXT_PUBLIC_SENTRY_DSN") ?? null;
  if (sentryDsn !== null && !esDireccionHttp(sentryDsn)) {
    throw new Error("La variable de entorno NEXT_PUBLIC_SENTRY_DSN no es una dirección válida");
  }
  return { ambiente, version, sentryDsn };
}

/** Nombres de las `<meta>` con que `layout.tsx` entrega al navegador la configuración que el servidor leyó al arrancar. */
export const METAS_CONFIGURACION = {
  ambiente: "abasto-ambiente",
  version: "abasto-version",
  sentryDsn: "abasto-sentry-dsn",
} as const;

/**
 * Lee del documento la configuración que publicó `layout.tsx`. El navegador no ve las variables de entorno
 * del servidor, y la versión se conoce al arrancar, no al construir. Devuelve `null` si falta o es inválida:
 * en el navegador, la configuración incompleta apaga el monitoreo, no la pantalla.
 */
export function leerConfiguracionDocumento(documento: ParentNode): ConfiguracionWeb | null {
  const meta = (nombre: string) => documento.querySelector<HTMLMetaElement>(`meta[name="${nombre}"]`)?.content;
  try {
    return leerConfiguracionWeb({
      ABASTO_AMBIENTE: meta(METAS_CONFIGURACION.ambiente),
      ABASTO_VERSION: meta(METAS_CONFIGURACION.version),
      NEXT_PUBLIC_SENTRY_DSN: meta(METAS_CONFIGURACION.sentryDsn),
    });
  } catch {
    return null;
  }
}
