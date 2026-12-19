// Formato único de error de las rutas de Better Auth (07 RF-API-003.CA1 y CA8; decisión 14.3 del plan B1): la web y la API muestran
// errores con la misma forma y los mismos códigos del catálogo de la API. Nunca se copia el `message` de Better Auth (está en inglés).
import { CABECERA_SOLICITUD } from "../monitoreo";
import { CODIGOS_PROBLEMA_DE_CONTRASENA, mensajeDelProblema, type ProblemaDeContrasena } from "./contrasena";

export type CodigoErrorAuth =
  | "NO_ENCONTRADO"
  | "CREDENCIALES_INVALIDAS"
  | "CORREO_NO_VERIFICADO"
  | "DEMASIADAS_SOLICITUDES"
  | "SIN_PERMISO"
  | "VALIDACION"
  | "NO_AUTENTICADO"
  | "ERROR_INTERNO";

export const CODIGOS_AUTH: readonly CodigoErrorAuth[] = [
  "NO_ENCONTRADO",
  "CREDENCIALES_INVALIDAS",
  "CORREO_NO_VERIFICADO",
  "DEMASIADAS_SOLICITUDES",
  "SIN_PERMISO",
  "VALIDACION",
  "NO_AUTENTICADO",
  "ERROR_INTERNO",
];

export const MENSAJES_AUTH: Record<CodigoErrorAuth, string> = {
  NO_ENCONTRADO: "No encontramos lo que buscas.",
  CREDENCIALES_INVALIDAS: "El correo o la contraseña no son correctos.",
  CORREO_NO_VERIFICADO: "Antes de entrar, confirma tu correo con el enlace que te enviamos.",
  DEMASIADAS_SOLICITUDES: "Hiciste muchas solicitudes seguidas. Espera {n} segundos y vuelve a intentar.",
  SIN_PERMISO: "No pudimos procesar esta solicitud. Vuelve a abrir Abasto e inténtalo de nuevo.",
  VALIDACION: "Revisa los datos marcados.",
  NO_AUTENTICADO: "Tu sesión terminó. Vuelve a entrar.",
  ERROR_INTERNO: "Algo falló de nuestro lado. Código de referencia: {solicitud_id}.",
};

export type CampoInvalido = {
  campo: string;
  codigo: "REQUERIDO" | "FORMATO_INVALIDO" | "FUERA_DE_RANGO" | "VALOR_NO_PERMITIDO";
  mensaje: string;
};

/**
 * El código con que `servidor.ts` rechaza a una cuenta de Google o Microsoft sin correo verificado por el proveedor; el manejador lo
 * lleva a `/entrar?error=`.
 */
export const CODIGO_PROVEEDOR_SIN_VERIFICAR = "CORREO_PROVEEDOR_NO_VERIFICADO";

const SEGUNDOS_DE_ESPERA_SIN_DATO = 60;

function mensajeDe(codigo: CodigoErrorAuth, solicitudId: string, detalle: Record<string, unknown> | undefined): string {
  const espera = detalle?.espera_segundos;
  return MENSAJES_AUTH[codigo]
    .replace("{solicitud_id}", solicitudId)
    .replace("{n}", typeof espera === "number" ? String(espera) : String(SEGUNDOS_DE_ESPERA_SIN_DATO));
}

export function respuestaError(
  estado: number,
  codigo: CodigoErrorAuth,
  opciones: {
    solicitudId: string;
    mensaje?: string;
    detalle?: Record<string, unknown>;
    campos?: CampoInvalido[];
    cabeceras?: HeadersInit;
  },
): Response {
  const cabeceras = new Headers(opciones.cabeceras);
  cabeceras.set("Cache-Control", "no-store");
  cabeceras.set(CABECERA_SOLICITUD, opciones.solicitudId);
  return Response.json(
    {
      error: {
        codigo,
        mensaje: opciones.mensaje ?? mensajeDe(codigo, opciones.solicitudId, opciones.detalle),
        detalle: opciones.detalle ?? {},
        campos: opciones.campos ?? [],
        traza_id: opciones.solicitudId,
      },
    },
    { status: estado, headers: cabeceras },
  );
}

const ESTADO_DE_REDIRECCION_MAXIMO = 399;
const ESTADO_SIN_SESION = 401;
export const ESTADO_DEMASIADAS = 429;
const ESTADO_ERROR_DE_SERVIDOR = 500;

export async function codigoDeBetterAuth(respuesta: Response): Promise<string | null> {
  try {
    const cuerpo: unknown = await respuesta.clone().json();
    if (typeof cuerpo === "object" && cuerpo !== null && "code" in cuerpo && typeof cuerpo.code === "string") return cuerpo.code;
  } catch {
    // Un cuerpo que no es JSON no trae código: se trata como cualquier otro 4xx.
  }
  return null;
}

/** 2xx y 3xx pasan intactas; 4xx y 5xx salen con el formato único y los códigos del catálogo (decisión 14.3). */
export async function traducirRespuestaAuth(respuesta: Response, solicitudId: string): Promise<Response> {
  if (respuesta.status <= ESTADO_DE_REDIRECCION_MAXIMO) return respuesta;
  if (respuesta.status >= ESTADO_ERROR_DE_SERVIDOR) return respuestaError(500, "ERROR_INTERNO", { solicitudId });
  if (respuesta.status === ESTADO_DEMASIADAS) {
    const bruto = Number(respuesta.headers.get("X-Retry-After") ?? respuesta.headers.get("Retry-After"));
    const espera = Number.isFinite(bruto) && bruto > 0 ? Math.ceil(bruto) : SEGUNDOS_DE_ESPERA_SIN_DATO;
    return respuestaError(429, "DEMASIADAS_SOLICITUDES", {
      solicitudId,
      detalle: { espera_segundos: espera },
      cabeceras: { "Retry-After": String(espera) },
    });
  }
  const codigo = await codigoDeBetterAuth(respuesta);
  if (codigo === "INVALID_EMAIL_OR_PASSWORD") return respuestaError(401, "CREDENCIALES_INVALIDAS", { solicitudId });
  if (codigo === "EMAIL_NOT_VERIFIED") return respuestaError(403, "CORREO_NO_VERIFICADO", { solicitudId });
  // Revisión #3: una sesión con la segunda clave activa que todavía no escribió el código (`servidor.ts`).
  if (codigo === "SEGUNDO_FACTOR_REQUERIDO") return respuestaError(403, "SIN_PERMISO", { solicitudId, detalle: { accion: "segundo_factor_requerido" } });
  if (codigo !== null && (CODIGOS_PROBLEMA_DE_CONTRASENA as readonly string[]).includes(codigo)) {
    // El mensaje es nuestro (01 RF-PLAT-001.CA4), nunca el de Better Auth, que está en inglés.
    const mensaje = mensajeDelProblema(codigo as ProblemaDeContrasena);
    return respuestaError(422, "VALIDACION", { solicitudId, campos: [{ campo: "password", codigo: "FUERA_DE_RANGO", mensaje }] });
  }
  if (respuesta.status === ESTADO_SIN_SESION) return respuestaError(401, "NO_AUTENTICADO", { solicitudId });
  return respuestaError(422, "VALIDACION", { solicitudId });
}
