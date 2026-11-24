import { isIP } from "node:net";

type Entorno = Record<string, string | undefined>;

/** La cabecera en que viene la IP de la persona: la de `ABASTO_WEB_IP_CABECERA` o, sin ella, `x-forwarded-for`. */
export function cabeceraDeIp(entorno: Entorno = process.env): string {
  return (entorno.ABASTO_WEB_IP_CABECERA ?? "").trim().toLowerCase() || "x-forwarded-for";
}

/** Copia de una petición de persona solo lo que una llamada interna a Better Auth necesita, con la IP en su cabecera de confianza. */
export function cabecerasDeLlamada(originales: Headers, nombres: readonly string[], entorno: Entorno = process.env): Headers {
  const copia = new Headers();
  for (const nombre of [...nombres, cabeceraDeIp(entorno)]) {
    const valor = originales.get(nombre);
    if (valor) copia.set(nombre, valor);
  }
  return copia;
}

/**
 * La IP de la persona según el proxy de confianza (decisión 14.7). `ABASTO_WEB_IP_CABECERA` nombra la cabecera que el proxy real
 * escribe y pisa siempre (por ejemplo `x-vercel-forwarded-for` en Vercel o `cf-connecting-ip` detrás de Cloudflare); sin ella rige
 * la regla de local: un único valor en `x-forwarded-for`. Con varios valores, uno que no es IP o sin cabecera, no hay IP (""), y
 * nunca se toma el primer valor de una lista, que es el que el cliente puede inventar.
 */
export function ipDelProxy(cabeceras: Headers, entorno: Record<string, string | undefined> = process.env): string {
  const valores = (cabeceras.get(cabeceraDeIp(entorno)) ?? "").split(",").map((v) => v.trim()).filter((v) => v !== "");
  return valores.length === 1 && isIP(valores[0]!) !== 0 ? valores[0]! : "";
}
