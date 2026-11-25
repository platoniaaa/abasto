import "server-only";

import { obtenerAuth } from "./auth/servidor";
import { PLAZO_PAGINA_MS } from "./invitacion";

// Rutas Público (token) de la baja de correos opcionales (RFC 8058): el token firmado va en el cuerpo y es el único control.
export const FORMATO_TOKEN_BAJA = /^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/;
export const BAJA_NO_SIRVE = "Este enlace ya no sirve. Puedes elegir tus correos en tu perfil de Abasto.";
export const BAJA_SIN_RED = "No pudimos abrir el enlace. Intenta de nuevo en unos minutos.";
/** Lo único que la página muestra como error: un código de la URL elige uno de estos textos, nunca se muestra el texto de la URL. */
export const ERRORES_BAJA: Readonly<Record<string, string>> = {
  "1": "No pudimos dejar de enviarte este correo. Intenta de nuevo en unos minutos.",
};

/** El texto del error de la página de baja, o `null`: un código desconocido (o un texto inventado) no muestra nada. */
export function errorDeBaja(codigo: string | undefined): string | null {
  return codigo !== undefined && Object.hasOwn(ERRORES_BAJA, codigo) ? ERRORES_BAJA[codigo]! : null;
}

/** `activo` dice si la persona todavía recibe la categoría: la página dice «Listo» por esto, no por la URL. */
export type RespuestaBaja =
  | { ok: true; categoria: string; nombre: string; mensaje: string; activo: boolean }
  | { ok: false; mensaje: string };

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
      signal: AbortSignal.timeout(PLAZO_PAGINA_MS),
    });
    const datos = (await r.json().catch(() => null)) as
      | { categoria: string; nombre: string; mensaje: string; activo?: boolean; error?: { mensaje?: string } }
      | null;
    if (r.ok && datos) {
      return { ok: true, categoria: datos.categoria, nombre: datos.nombre, mensaje: datos.mensaje, activo: datos.activo !== false };
    }
    // 4xx: el token no sirve. 5xx: falla nuestra. Los textos son fijos: no se repite lo que venga en la respuesta.
    return { ok: false, mensaje: r.status < 500 ? BAJA_NO_SIRVE : BAJA_SIN_RED };
  } catch {
    return { ok: false, mensaje: BAJA_SIN_RED };
  }
}
