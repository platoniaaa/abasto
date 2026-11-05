import "server-only";

// Manejador de `/api/auth/*` (06 RF-SEG-033.CA1, RF-SEG-018.CA2, RF-SEG-017.CA1; decisiones 14.1 a 14.7 y 14.18 del plan B1). Todo
// lo que llega a Better Auth pasa antes por aquí: lista cerrada, `Origin`, IP, registro sin revelar la cuenta y formato único de error.
import { CABECERA_SOLICITUD, nuevaSolicitud } from "../monitoreo";
import { ESTADO_DEMASIADAS, MENSAJES_DE_CAMPO, codigoDeBetterAuth, respuestaError, traducirRespuestaAuth } from "./errores";
import { rutaPermitida } from "./rutas";
import { type AuthAbasto, type DependenciasAuth, obtenerAuth } from "./servidor";
import { puedeEnviarCorreoCuenta } from "./tasa";
import type { ConfiguracionAuth } from "./configuracion_auth";

export const RESPUESTA_REGISTRO = { estado: "revisa_tu_correo" } as const;

const PREFIJO_RUTA = "/api/auth";
const CABECERA_IP = "x-forwarded-for";
const CODIGO_USUARIO_EXISTENTE = "USER_ALREADY_EXISTS";

function respuestaDeRegistro(): Response {
  return Response.json(RESPUESTA_REGISTRO, { status: 200, headers: { "Cache-Control": "no-store" } });
}

const FORMA_DE_CORREO = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function nombreEnBlanco(cuerpo: unknown): boolean {
  if (typeof cuerpo !== "object" || cuerpo === null || Array.isArray(cuerpo)) return false;
  const { name } = cuerpo as Record<string, unknown>;
  return typeof name === "string" && name.trim() === "";
}

/**
 * El cuerpo de un registro que Better Auth aceptaría por forma (name, email y password como texto). Solo con un cuerpo así se mira si
 * la cuenta existe: uno inválido siempre pasa por Better Auth y da el mismo 422 exista o no la cuenta (RF-SEG-013.CA4, decisión 14.4).
 * Devuelve el cuerpo con el correo normalizado, que es el que se pasa a Better Auth.
 */
function cuerpoDeRegistroValido(cuerpo: unknown): Record<string, unknown> | null {
  if (typeof cuerpo !== "object" || cuerpo === null || Array.isArray(cuerpo)) return null;
  const { name, email, password } = cuerpo as Record<string, unknown>;
  if (typeof name !== "string" || name.trim() === "" || typeof password !== "string" || typeof email !== "string") return null;
  const correo = email.trim().toLowerCase();
  if (!FORMA_DE_CORREO.test(correo)) return null;
  return { ...cuerpo, email: correo };
}

export function crearManejador(
  auth: AuthAbasto,
  config: ConfiguracionAuth,
  dependencias: DependenciasAuth,
): (peticion: Request) => Promise<Response> {
  const hayGoogle = config.google !== null;

  async function registrar(peticion: Request, solicitudId: string): Promise<Response> {
    const texto = await peticion.text();
    let cuerpo: unknown = null;
    try {
      cuerpo = JSON.parse(texto);
    } catch {
      cuerpo = null;
    }
    // Better Auth acepta un `name` de solo espacios; el nombre es obligatorio, exista o no la cuenta.
    if (nombreEnBlanco(cuerpo)) {
      return respuestaError(422, "VALIDACION", {
        solicitudId,
        campos: [{ campo: "name", codigo: "REQUERIDO", mensaje: MENSAJES_DE_CAMPO.REQUERIDO }],
      });
    }
    const valido = cuerpoDeRegistroValido(cuerpo);
    if (valido !== null) {
      const correo = valido.email as string;
      const existe = await dependencias.pool.query('SELECT 1 FROM "user" WHERE email = $1', [correo]);
      if (existe.rows.length > 0) {
        // No se llama a Better Auth para crear nada, pero la regla de tasa por IP de la ruta se cuenta igual (con un cuerpo vacío que
        // Better Auth rechaza sin tocar la base): si no, el 429 distinguiría a los correos nuevos de los existentes.
        const conteo = await auth.handler(new Request(peticion.url, { method: "POST", headers: peticion.headers, body: "{}" }));
        if (conteo.status === ESTADO_DEMASIADAS) return traducirRespuestaAuth(conteo, solicitudId);
        if (await puedeEnviarCorreoCuenta(dependencias.pool, "correo-cuenta", correo)) {
          await dependencias.correo.enviar({
            plantilla: "ya_tienes_cuenta",
            destinatario: correo,
            datos: { enlace_entrar: `${config.urlWeb}/entrar`, enlace_recuperar: `${config.urlWeb}/recuperar-contrasena` },
          });
        }
        return respuestaDeRegistro();
      }
    }
    const respuesta = await auth.handler(
      new Request(peticion.url, { method: "POST", headers: peticion.headers, body: valido === null ? texto : JSON.stringify(valido) }),
    );
    if (respuesta.ok) return respuestaDeRegistro();
    if ((await codigoDeBetterAuth(respuesta))?.startsWith(CODIGO_USUARIO_EXISTENTE)) return respuestaDeRegistro();
    return traducirRespuestaAuth(respuesta, solicitudId);
  }

  return async (peticion) => {
    const solicitudId = peticion.headers.get(CABECERA_SOLICITUD) ?? nuevaSolicitud();
    const { pathname } = new URL(peticion.url);
    const ruta = pathname.startsWith(`${PREFIJO_RUTA}/`) ? pathname.slice(PREFIJO_RUTA.length) : null;
    const permitida = ruta === null ? null : rutaPermitida(peticion.method, ruta, { google: hayGoogle });
    // (1) Lista cerrada: nada fuera de ella llega a Better Auth (decisión 14.1).
    if (permitida === null) return respuestaError(404, "NO_ENCONTRADO", { solicitudId });
    // (2) Toda escritura exige el Origin de la web (decisión 14.18).
    if (peticion.method !== "GET" && peticion.headers.get("origin") !== config.urlWeb) {
      return respuestaError(403, "SIN_PERMISO", { solicitudId, detalle: { accion: "origen_no_permitido" } });
    }
    try {
      if (permitida.nombre === "signUpEmail") return await registrar(peticion, solicitudId);
      const respuesta = await auth.handler(peticion);
      return await traducirRespuestaAuth(respuesta, solicitudId);
    } catch (error) {
      // Solo el nombre del error y la solicitud: un mensaje podría traer un correo, un enlace o un token.
      console.error(`auth: error interno (${error instanceof Error ? error.name : "desconocido"}) en la solicitud ${solicitudId}`);
      return respuestaError(500, "ERROR_INTERNO", { solicitudId });
    }
  };
}

let manejador: ((peticion: Request) => Promise<Response>) | null = null;

/** El manejador de `/api/auth/[...todo]`: perezoso, como `obtenerAuth` (lee el entorno en la primera petición, no al importar). */
export async function manejarAuth(peticion: Request): Promise<Response> {
  if (manejador === null) {
    const { auth, config, dependencias } = obtenerAuth();
    manejador = crearManejador(auth, config, dependencias);
  }
  return manejador(peticion);
}

/**
 * Llama a una ruta de Better Auth con su tasa (decisión 14.5): arma una `Request` con el `Origin` de la web y la IP de la petición
 * original y la pasa por el mismo manejador, así que la lista cerrada, el `Origin`, la tasa y el formato de errores valen igual.
 */
export async function llamarAuth(
  ruta: string,
  opciones: { metodo?: "GET" | "POST"; cuerpo?: unknown; cabeceras: Headers },
): Promise<Response> {
  const { config } = obtenerAuth();
  const metodo = opciones.metodo ?? (opciones.cuerpo === undefined ? "GET" : "POST");
  const cabeceras = new Headers();
  for (const nombre of ["cookie", CABECERA_IP, CABECERA_SOLICITUD]) {
    const valor = opciones.cabeceras.get(nombre);
    if (valor) cabeceras.set(nombre, valor);
  }
  cabeceras.set("Origin", config.urlWeb);
  const init: RequestInit = { method: metodo, headers: cabeceras };
  if (opciones.cuerpo !== undefined && metodo !== "GET") {
    cabeceras.set("Content-Type", "application/json");
    init.body = JSON.stringify(opciones.cuerpo);
  }
  return manejarAuth(new Request(`${config.urlWeb}${PREFIJO_RUTA}${ruta}`, init));
}

type DestinoDeCookies = { set(nombre: string, valor: string, opciones: Record<string, unknown>): void };

function valorSinCodificar(valor: string): string {
  try {
    return decodeURIComponent(valor);
  } catch {
    return valor;
  }
}

/** Pasa las `Set-Cookie` de una respuesta de Better Auth a `cookies()` de Next.js (para una acción de servidor). */
export function copiarCookies(respuesta: Response, destino: DestinoDeCookies): void {
  for (const linea of respuesta.headers.getSetCookie()) {
    const [par, ...atributos] = linea.split(";").map((parte) => parte.trim());
    const igual = par.indexOf("=");
    if (igual <= 0) continue;
    const opciones: Record<string, unknown> = {};
    for (const atributo of atributos) {
      const [nombre, ...resto] = atributo.split("=");
      const valor = resto.join("=");
      switch (nombre.toLowerCase()) {
        case "path": opciones.path = valor; break;
        case "domain": opciones.domain = valor; break;
        case "max-age": opciones.maxAge = Number(valor); break;
        case "expires": opciones.expires = new Date(valor); break;
        case "httponly": opciones.httpOnly = true; break;
        case "secure": opciones.secure = true; break;
        case "samesite": opciones.sameSite = valor.toLowerCase(); break;
        default: break;
      }
    }
    destino.set(par.slice(0, igual), valorSinCodificar(par.slice(igual + 1)), opciones);
  }
}
