import "server-only";

// El aviso de «entraste desde un dispositivo nuevo» (proto/correos, parte 2). Lo dispara el gancho `after` de Better Auth en toda
// sesión nueva, así no depende de que la pantalla de entrada lo pida: quien entra con una contraseña robada directo contra
// /api/auth, con una invitación pendiente, sin empresa o como super-admin, también queda anotado. La API guarda solo un HMAC.
import { isIP } from "node:net";

export const RUTA_DISPOSITIVO = "/api/v1/sesion/dispositivo";
const LARGO_MAX_AGENTE = 512;
const PLAZO_MS = 3000;

/**
 * La IP de la persona solo si la fijó el proxy de confianza: la misma regla que la tasa de Better Auth (decisión 14.7). Con un solo
 * valor en `x-forwarded-for` es la que puso el proxy; con varios, alguien agregó los suyos, y sin cabecera no hay IP: en esos casos
 * va vacía y la API usa una red «desconocida». Nunca se toma el primer valor, que es el que el cliente puede inventar.
 * TODO(definitiva): con el proxy real (Vercel o Render), leer la cabecera que ese proxy firma o la posición que agrega.
 */
export function ipDeConfianza(cabeceras: Headers): string {
  const valores = (cabeceras.get("x-forwarded-for") ?? "").split(",").map((v) => v.trim()).filter((v) => v !== "");
  return valores.length === 1 && isIP(valores[0]!) !== 0 ? valores[0]! : "";
}

/** El cuerpo para la API: el user agent de la petición (recortado) y la IP de confianza. La API no guarda ninguno de los dos. */
export function cuerpoDelDispositivo(cabeceras: Headers): { agente: string; ip: string } {
  return { agente: (cabeceras.get("user-agent") ?? "").slice(0, LARGO_MAX_AGENTE), ip: ipDeConfianza(cabeceras) };
}

/**
 * Avisa a la API con el token de la sesión recién creada. A lo mejor posible: si la API no responde, la persona entra igual y en
 * el registro queda solo el estado o el nombre del error (nunca el token, la IP ni el user agent).
 */
export async function anotarDispositivo(
  dependencias: { urlApi: string; fetch?: typeof fetch },
  token: string,
  cabeceras: Headers,
): Promise<boolean> {
  try {
    const respuesta = await (dependencias.fetch ?? fetch)(`${dependencias.urlApi}${RUTA_DISPOSITIVO}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(cuerpoDelDispositivo(cabeceras)),
      cache: "no-store",
      signal: AbortSignal.timeout(PLAZO_MS),
    });
    if (!respuesta.ok) console.error(`auth: no se pudo anotar el dispositivo (${respuesta.status})`);
    return respuesta.ok;
  } catch (error) {
    console.error(`auth: no se pudo anotar el dispositivo (${error instanceof Error ? error.name : "desconocido"})`);
    return false;
  }
}
