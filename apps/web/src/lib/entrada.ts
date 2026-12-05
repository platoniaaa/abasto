import "server-only";

// Lo que pasa justo después de entrar: elige la empresa y decide a qué pantalla va la persona.
import { type RespuestaApi, crearClienteApi, type OpcionesLlamada } from "./api";
import { copiarCookies, llamarAuth } from "./auth/manejador";
import { obtenerAuth } from "./auth/servidor";
import { AVISO_OTRO_CORREO } from "./aviso_invitacion";
import { COOKIE_INVITACION, type InvitacionRecordada, invitacionDeLaPersona } from "./invitacion";
import { PLAZO_AL_ENTRAR_MS, type Presupuesto, presupuesto } from "./plazo";
import { planDeInteres } from "./plan_interes";
import { COOKIE_PLAN_INTERES } from "./planes";
import { COOKIE_VOLVER, rutaDeRegreso } from "./volver_a";

/** Un límite del plan con su uso: `limite` nulo es sin límite; `texto` solo si se alcanzó (lo escribe la API, no la web). */
export type Cupo = {
  clave:
    | "limite_sucursales"
    | "limite_usuarios"
    | "limite_productos"
    | "limite_proveedores"
    | "limite_cargas_mes"
    | "limite_mensajes_abastin_mes"
    | "historial_meses";
  limite: number | null;
  usado: number;
  alcanzado: boolean;
  texto: string | null;
};

export type SesionApi = {
  usuario: { id: string; nombre: string | null; correo: string; es_super_admin?: boolean };
  empresa_activa: {
    id: string;
    nombre_fantasia: string;
    estado?: "activa" | "suspendida" | "por_eliminar";
    rol: string;
    plan_codigo: string;
    /** Los límites suaves del plan (Gratis para siempre, 25-11-2026); vacío para el Encargado. */
    cupos?: Cupo[];
  } | null;
  empresa_sugerida_id: string | null;
  /** Las empresas con membresía activa; `estado` y `rol` siempre vienen de la API (opcionales para los dobles de prueba). */
  empresas: { empresa_id: string; nombre_fantasia: string; estado?: "activa" | "suspendida" | "por_eliminar"; rol?: string }[];
  terminos_pendientes: boolean;
  terminos_version_vigente: string;
};

/** La pantalla donde se aceptan los términos antes de seguir: con Google o Microsoft, o con una versión nueva (01 RF-PLAT-002.CA1, RF-PLAT-007.CA3). */
export const RUTA_ACEPTAR_TERMINOS = "/aceptar-terminos";

const PLAZO_ONBOARDING_MS = 5000;

type Galletas = Parameters<typeof copiarCookies>[1] & {
  get(nombre: string): { value: string } | undefined;
  delete(nombre: string): unknown;
};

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

/** La invitación que abrió antes de entrar; una que no es suya se olvida. Si la consulta falló, la cookie queda. */
async function invitacionParaSeguir(cookie: string, galletas: Galletas, queda: Presupuesto): Promise<InvitacionRecordada> {
  const token = galletas.get(COOKIE_INVITACION)?.value;
  if (!token) return { tipo: "ninguna" };
  const sesion = await obtenerAuth().auth.api.getSession({ headers: new Headers({ cookie }) });
  if (!sesion) return { tipo: "ninguna" };
  const invitacion = await invitacionDeLaPersona(token, { correo: sesion.user.email, correoVerificado: sesion.user.emailVerified }, queda(PLAZO_AL_ENTRAR_MS));
  if (invitacion.tipo === "ajena") galletas.delete(COOKIE_INVITACION);
  return invitacion;
}

/** Abre la empresa en la sesión y pasa su cookie al navegador. */
async function activarEmpresa(empresaId: string, cookie: string, cabeceras: Headers, galletas: Galletas): Promise<boolean> {
  const conCookie = new Headers(cabeceras);
  conCookie.set("cookie", cookie);
  const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: empresaId }, cabeceras: conCookie });
  if (activa.ok) copiarCookies(activa, galletas);
  return activa.ok;
}

/** La invitación abierta, si es suya; si no, activa la empresa de la persona, si tiene, y devuelve la ruta de destino. */
export async function destinoTrasEntrar(cookie: string, cabeceras: Headers, galletas: Galletas, queda: Presupuesto = presupuesto()): Promise<string> {
  const llamar = clienteConCookie(cookie);
  let sesion: RespuestaApi<SesionApi>;
  try {
    sesion = await llamar<SesionApi>("/api/v1/sesion", { plazoMs: queda() });
  } catch {
    return "/entrar?error=sesion";
  }
  if (!sesion.ok) return "/entrar?error=sesion";
  // El plan elegido en la portada por otra persona en este navegador no es de quien entra.
  const plan = galletas.get(COOKIE_PLAN_INTERES)?.value;
  if (plan !== undefined && !planDeInteres(plan, sesion.datos.usuario.correo)) galletas.delete(COOKIE_PLAN_INTERES);
  const empresaId = sesion.datos.empresa_activa?.id ?? sesion.datos.empresa_sugerida_id ?? sesion.datos.empresas[0]?.empresa_id;
  if (sesion.datos.terminos_pendientes) {
    // Con la empresa abierta puede exportar sus datos o cancelar su borrado sin aceptar (07 RF-API-002.CA5). Si no se abre, igual acepta.
    if (empresaId && !sesion.datos.empresa_activa && !sesion.datos.usuario.es_super_admin) {
      await activarEmpresa(empresaId, cookie, cabeceras, galletas).catch(() => false);
    }
    return RUTA_ACEPTAR_TERMINOS;
  }
  if (sesion.datos.usuario.es_super_admin) return "/plataforma"; // el fundador no pertenece a empresas (01 RF-ADM-001)
  const invitacion = await invitacionParaSeguir(cookie, galletas, queda);
  if (invitacion.tipo === "suya") return invitacion.destino;
  const aviso = invitacion.tipo === "ajena" && invitacion.deOtroCorreo ? `?aviso=${AVISO_OTRO_CORREO}` : "";
  // Ya se esperó la consulta una vez: /crear-empresa ofrece reintentarla en vez de esperarla de nuevo.
  if (!empresaId) return invitacion.tipo === "sin_respuesta" ? "/crear-empresa?invitacion=sin_revisar" : `/crear-empresa${aviso}`;
  if (!(await activarEmpresa(empresaId, cookie, cabeceras, galletas))) return "/entrar?error=sesion";
  // El dispositivo ya lo anotó el gancho `after` de Better Auth al crear la sesión (lib/auth/dispositivo.ts).
  // Solo elige entre dos pantallas: si no responde, la persona entra igual.
  const onboarding = await llamar<{ estado: string }>("/api/v1/onboarding", { plazoMs: queda(PLAZO_ONBOARDING_MS) }).catch(() => null);
  const administra = sesion.datos.empresas.find((e) => e.empresa_id === empresaId);
  if (onboarding?.ok && ["no_iniciado", "en_curso"].includes(onboarding.datos.estado) && administra) return `/arranque${aviso}`;
  // Iba a un enlace del correo (aprobar, «Ahora no», «Quiero ajustarla»): vuelve ahí, solo si es una de esas rutas.
  const enlace = rutaDeRegreso(galletas.get(COOKIE_VOLVER)?.value);
  if (enlace) {
    galletas.delete(COOKIE_VOLVER);
    return enlace;
  }
  return `/inicio${aviso}`;
}

/** Después de entrar con un proveedor o de aceptar los términos: el mismo camino que el ingreso con contraseña. Solo devuelve rutas internas. */
export async function seguirTrasEntrar(cookie: string, cabeceras: Headers, galletas: Galletas, queda?: Presupuesto): Promise<string> {
  return destinoTrasEntrar(cookie, cabeceras, galletas, queda);
}
