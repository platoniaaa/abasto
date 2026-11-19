// Las rutas `POST /flujo/**` llaman a la API con la sesión de la persona: igual que `/api/auth/*` (decisión 14.18), exigen el
// `Origin` de la web para que otro sitio no pueda disparar una escritura con la cookie (revisión de seguridad B4).
import { obtenerAuth } from "./auth/servidor";

/** 403 si la petición no trae el `Origin` exacto de la web; `null` si puede seguir. */
export function rechazoDeOrigen(peticion: Request, urlWeb: string): Response | null {
  if (peticion.headers.get("origin") === urlWeb) return null;
  return Response.json({ error: { codigo: "SIN_PERMISO", mensaje: "Esta acción solo se puede hacer desde Abasto." } }, { status: 403 });
}

/** `rechazoDeOrigen` con la URL de la web de la configuración. */
export function exigirOrigen(peticion: Request): Response | null {
  return rechazoDeOrigen(peticion, obtenerAuth().config.urlWeb);
}
