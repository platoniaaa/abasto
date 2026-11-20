import "server-only";

import { obtenerAuth } from "./auth/servidor";

// Rutas Público (token) de la baja de correos opcionales (RFC 8058): el token firmado va en el cuerpo y es el único control.
export const FORMATO_TOKEN_BAJA = /^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/;
export const BAJA_NO_SIRVE = "Este enlace ya no sirve. Puedes elegir tus correos en tu perfil de Abasto.";

export type RespuestaBaja = { ok: true; categoria: string; nombre: string; mensaje: string } | { ok: false; mensaje: string };

export async function llamarBaja(accion: "consultar" | "aplicar", token: string): Promise<RespuestaBaja> {
  if (!FORMATO_TOKEN_BAJA.test(token)) return { ok: false, mensaje: BAJA_NO_SIRVE };
  try {
    const { config } = obtenerAuth();
    const ruta = accion === "consultar" ? "/api/v1/correo/baja/consultar" : "/api/v1/correo/baja";
    const r = await fetch(`${config.urlApi}${ruta}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ token }),
      cache: "no-store",
    });
    const datos = (await r.json().catch(() => null)) as { categoria: string; nombre: string; mensaje: string; error?: { mensaje?: string } } | null;
    if (r.ok && datos) return { ok: true, categoria: datos.categoria, nombre: datos.nombre, mensaje: datos.mensaje };
    return { ok: false, mensaje: datos?.error?.mensaje ?? BAJA_NO_SIRVE };
  } catch {
    return { ok: false, mensaje: "No pudimos abrir el enlace. Intenta de nuevo en unos minutos." };
  }
}
