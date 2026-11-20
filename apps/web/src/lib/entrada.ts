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

/**
 * Al entrar, la API anota el navegador (solo guarda un HMAC con clave; ni la IP ni el user agent) y, si es nuevo, avisa por
 * correo. A lo mejor posible: si falla, la persona entra igual.
 */
export async function anotarDispositivo(llamar: <T>(ruta: string, opciones?: OpcionesLlamada) => Promise<RespuestaApi<T>>, cabeceras: Headers): Promise<void> {
  const ip = ((cabeceras.get("x-forwarded-for") ?? cabeceras.get("x-real-ip") ?? "").split(",")[0] ?? "").trim().slice(0, 64);
  try {
    await llamar("/api/v1/sesion/dispositivo", { metodo: "POST", cuerpo: { agente: (cabeceras.get("user-agent") ?? "").slice(0, 512), ip } });
  } catch {
    // el aviso de dispositivo nuevo no detiene la entrada
  }
}

/** Activa la empresa de la persona, si tiene, y devuelve la ruta de destino. */
export async function destinoTrasEntrar(cookie: string, cabeceras: Headers, galletas: Galletas): Promise<string> {
  const llamar = clienteConCookie(cookie);
  const sesion = await llamar<SesionApi>("/api/v1/sesion");
  if (!sesion.ok) return "/entrar?error=sesion";
  if (sesion.datos.usuario.es_super_admin) return "/plataforma"; // el fundador no pertenece a empresas (01 RF-ADM-001)
  const empresaId = sesion.datos.empresa_sugerida_id ?? sesion.datos.empresas[0]?.empresa_id;
  if (!empresaId) return "/crear-empresa";
  const conCookie = new Headers(cabeceras);
  conCookie.set("cookie", cookie);
  const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: empresaId }, cabeceras: conCookie });
  if (!activa.ok) return "/entrar?error=sesion";
  copiarCookies(activa, galletas);
  await anotarDispositivo(llamar, cabeceras);
  const onboarding = await llamar<{ estado: string }>("/api/v1/onboarding");
  const administra = sesion.datos.empresas.find((e) => e.empresa_id === empresaId);
  return onboarding.ok && ["no_iniciado", "en_curso"].includes(onboarding.datos.estado) && administra ? "/arranque" : "/inicio";
}
