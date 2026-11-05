// Formato único de error de las rutas de Better Auth (07 RF-API-003.CA1 y CA8; decisión 14.3 del plan B1): la web y la API muestran
// errores con la misma forma y los mismos códigos del catálogo de la API. Nunca se copia el `message` de Better Auth (está en inglés).
import { CABECERA_SOLICITUD } from "../monitoreo";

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

type ErrorDeBetterAuth = { codigo: string | null; mensaje: string | null };

async function leerErrorDeBetterAuth(respuesta: Response): Promise<ErrorDeBetterAuth> {
  try {
    const cuerpo: unknown = await respuesta.clone().json();
    if (typeof cuerpo === "object" && cuerpo !== null) {
      const { code, message } = cuerpo as Record<string, unknown>;
      return { codigo: typeof code === "string" ? code : null, mensaje: typeof message === "string" ? message : null };
    }
  } catch {
    // Un cuerpo que no es JSON no trae código: se trata como cualquier otro 4xx.
  }
  return { codigo: null, mensaje: null };
}

export async function codigoDeBetterAuth(respuesta: Response): Promise<string | null> {
  return (await leerErrorDeBetterAuth(respuesta)).codigo;
}

export const MENSAJES_DE_CAMPO: Record<"REQUERIDO" | "FORMATO_INVALIDO", string> = {
  REQUERIDO: "Este dato es obligatorio.",
  FORMATO_INVALIDO: "Este dato no tiene un formato válido.",
};
// Better Auth dice `[body.<campo>] <texto en inglés>`. Solo se toma el nombre del campo (un identificador) y si el texto dice que
// el valor no llegó; el texto en inglés nunca se copia (decisión 14.3).
const MENSAJE_DE_VALIDACION = /^\[(?:body|query)\.([A-Za-z][A-Za-z0-9_]*)\]\s*([\s\S]*)$/;
const VALOR_AUSENTE = "received undefined";

function campo(nombre: string, codigo: "REQUERIDO" | "FORMATO_INVALIDO"): CampoInvalido {
  return { campo: nombre, codigo, mensaje: MENSAJES_DE_CAMPO[codigo] };
}

/** Los campos que marca una validación de Better Auth (`VALIDATION_ERROR` o `INVALID_EMAIL`); vacío si no dice cuál. */
export function camposDeValidacion(error: ErrorDeBetterAuth): CampoInvalido[] {
  if (error.codigo === "INVALID_EMAIL") return [campo("email", "FORMATO_INVALIDO")];
  if (error.codigo !== "VALIDATION_ERROR" || error.mensaje === null) return [];
  const partes = MENSAJE_DE_VALIDACION.exec(error.mensaje);
  if (partes === null) return [];
  return [campo(partes[1], partes[2].includes(VALOR_AUSENTE) ? "REQUERIDO" : "FORMATO_INVALIDO")];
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
  const error = await leerErrorDeBetterAuth(respuesta);
  const codigo = error.codigo;
  if (codigo === "INVALID_EMAIL_OR_PASSWORD") return respuestaError(401, "CREDENCIALES_INVALIDAS", { solicitudId });
  if (codigo === "EMAIL_NOT_VERIFIED") return respuestaError(403, "CORREO_NO_VERIFICADO", { solicitudId });
  if (respuesta.status === ESTADO_SIN_SESION) return respuestaError(401, "NO_AUTENTICADO", { solicitudId });
  return respuestaError(422, "VALIDACION", { solicitudId, campos: camposDeValidacion(error) });
}
