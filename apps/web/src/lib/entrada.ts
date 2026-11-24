import "server-only";

// Lo que pasa justo después de entrar: elige la empresa y decide a qué pantalla va la persona.
import { type RespuestaApi, crearClienteApi, type OpcionesLlamada } from "./api";
import { copiarCookies, llamarAuth } from "./auth/manejador";
import { obtenerAuth } from "./auth/servidor";

export type SesionApi = {
  usuario: { id: string; nombre: string | null; correo: string; es_super_admin?: boolean };
  empresa_activa: {
    id: string;
    nombre_fantasia: string;
    rol: string;
    plan_codigo: string;
    /** La prueba de 30 días (decisión del fundador, 17-11-2026). */
    prueba_vence_en?: string | null;
    prueba_vencida?: boolean;
  } | null;
  empresa_sugerida_id: string | null;
  empresas: { empresa_id: string; nombre_fantasia: string }[];
  terminos_pendientes: boolean;
  terminos_version_vigente: string;
};

/** La pantalla donde se aceptan los términos antes de seguir: con Google o Microsoft, o con una versión nueva (01 RF-PLAT-002.CA1, RF-PLAT-007.CA3). */
export const RUTA_ACEPTAR_TERMINOS = "/aceptar-terminos";

type Galletas = Parameters<typeof copiarCookies>[1];

/** Llama a la API con la cookie recién emitida: en esta misma petición `headers()` todavía no la trae. */
function clienteConCookie(cookie: string): <T>(ruta: string, opciones?: OpcionesLlamada) => Promise<RespuestaApi<T>> {
  const { auth, config } = obtenerAuth();
  return crearClienteApi({
    urlApi: config.urlApi,
    obtenerToken: async () => (await auth.api.getToken({ headers: new Headers({ cookie }) })).token,
  });
}

/** Una llamada a la API con una cookie recién emitida (por ejemplo, justo después de activar la empresa). */
export function llamarApiConCookie<T>(cookie: string, ruta: string, opciones?: OpcionesLlamada): Promise<RespuestaApi<T>> {
  return clienteConCookie(cookie)<T>(ruta, opciones);
}

export function cookieDe(respuesta: Response): string {
  return respuesta.headers.getSetCookie().map((c) => c.split(";")[0]).join("; ");
}

/** Activa la empresa de la persona, si tiene, y devuelve la ruta de destino. */
export async function destinoTrasEntrar(cookie: string, cabeceras: Headers, galletas: Galletas): Promise<string> {
  const llamar = clienteConCookie(cookie);
  const sesion = await llamar<SesionApi>("/api/v1/sesion");
  if (!sesion.ok) return "/entrar?error=sesion";
  if (sesion.datos.terminos_pendientes) return RUTA_ACEPTAR_TERMINOS;
  if (sesion.datos.usuario.es_super_admin) return "/plataforma"; // el fundador no pertenece a empresas (01 RF-ADM-001)
  const empresaId = sesion.datos.empresa_sugerida_id ?? sesion.datos.empresas[0]?.empresa_id;
  if (!empresaId) return "/crear-empresa";
  const conCookie = new Headers(cabeceras);
  conCookie.set("cookie", cookie);
  const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: empresaId }, cabeceras: conCookie });
  if (!activa.ok) return "/entrar?error=sesion";
  copiarCookies(activa, galletas);
  // El dispositivo ya lo anotó el gancho `after` de Better Auth al crear la sesión (lib/auth/dispositivo.ts).
  const onboarding = await llamar<{ estado: string }>("/api/v1/onboarding");
  const administra = sesion.datos.empresas.find((e) => e.empresa_id === empresaId);
  return onboarding.ok && ["no_iniciado", "en_curso"].includes(onboarding.datos.estado) && administra ? "/arranque" : "/inicio";
}

/**
 * Después de entrar con un proveedor (o de aceptar los términos): términos pendientes primero; después la invitación abierta, si hay,
 * y si no el mismo camino que el ingreso con contraseña. Solo devuelve rutas internas.
 */
export async function seguirTrasEntrar(cookie: string, cabeceras: Headers, galletas: Galletas, invitacion: string | null): Promise<string> {
  let sesion: RespuestaApi<SesionApi>;
  try {
    sesion = await llamarApiConCookie<SesionApi>(cookie, "/api/v1/sesion");
  } catch {
    return "/entrar?error=sesion";
  }
  if (!sesion.ok) return "/entrar?error=sesion";
  if (sesion.datos.terminos_pendientes) return RUTA_ACEPTAR_TERMINOS;
  return invitacion ?? (await destinoTrasEntrar(cookie, cabeceras, galletas));
}
