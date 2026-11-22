import { isIP } from "node:net";

/**
 * La IP de la persona según el proxy de confianza (decisión 14.7). `ABASTO_WEB_IP_CABECERA` nombra la cabecera que el proxy real
 * escribe y pisa siempre (por ejemplo `x-vercel-forwarded-for` en Vercel o `cf-connecting-ip` detrás de Cloudflare); sin ella rige
 * la regla de local: un único valor en `x-forwarded-for`. Con varios valores, uno que no es IP o sin cabecera, no hay IP (""), y
 * nunca se toma el primer valor de una lista, que es el que el cliente puede inventar.
 */
export function ipDelProxy(cabeceras: Headers, entorno: Record<string, string | undefined> = process.env): string {
  const cabecera = (entorno.ABASTO_WEB_IP_CABECERA ?? "").trim().toLowerCase() || "x-forwarded-for";
  const valores = (cabeceras.get(cabecera) ?? "").split(",").map((v) => v.trim()).filter((v) => v !== "");
  return valores.length === 1 && isIP(valores[0]!) !== 0 ? valores[0]! : "";
}
