import "server-only";

// Manejador de `/api/auth/*` (06 RF-SEG-033.CA1, RF-SEG-018.CA2, RF-SEG-017.CA1; decisiones 14.1 a 14.7 y 14.18 del plan B1). Todo
// lo que llega a Better Auth pasa antes por aquí: lista cerrada, `Origin`, IP, registro sin revelar la cuenta y formato único de error.
import { CABECERA_SOLICITUD, nuevaSolicitud } from "../monitoreo";
import { mensajeContrasena, problemaDeContrasena } from "./contrasena";
import {
  type CampoInvalido, CODIGO_PROVEEDOR_SIN_VERIFICAR, ESTADO_DEMASIADAS, codigoDeBetterAuth, respuestaError, traducirRespuestaAuth,
} from "./errores";
import { ipDelProxy } from "./ip_proxy";
import { proveedoresActivos } from "./proveedores";
import { cookieDeRegistro, hashDeContrasena } from "./prueba_registro";
import { cuerpoSocialPermitido, rutaPermitida } from "./rutas";
import { type AuthAbasto, type DependenciasAuth, obtenerAuth } from "./servidor";
import { puedeEnviarCorreoCuenta } from "./tasa";
import type { ConfiguracionAuth } from "./configuracion_auth";

export const RESPUESTA_REGISTRO = { estado: "revisa_tu_correo" } as const;

const PREFIJO_RUTA = "/api/auth";
const CABECERA_IP = "x-forwarded-for";
const IP_DESCONOCIDA = "sin-ip";
const CODIGO_USUARIO_EXISTENTE = "USER_ALREADY_EXISTS";

function respuestaDeRegistro(cookie: string): Response {
  return Response.json(RESPUESTA_REGISTRO, { status: 200, headers: { "Cache-Control": "no-store", "Set-Cookie": cookie } });
}

const FORMA_DE_CORREO = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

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

/**
 * Copia la petición con `x-forwarded-for` = la IP del proxy de confianza (`ip_proxy.ts`, `ABASTO_WEB_IP_CABECERA`) o `sin-ip`
 * (decisión 14.7: sin IP confiable, todos al mismo cubo). Así Better Auth nunca cuenta una IP que el cliente pudo inventar.
 */
function conIp(peticion: Request, cuerpo: string | undefined): Request {
  const cabeceras = new Headers(peticion.headers);
  cabeceras.set(CABECERA_IP, ipDelProxy(peticion.headers) || IP_DESCONOCIDA);
  if (cuerpo === undefined) return new Request(peticion, { headers: cabeceras });
  return new Request(peticion.url, { method: peticion.method, headers: cabeceras, body: cuerpo });
}

const MENSAJE_TERMINOS = "Para crear tu cuenta tienes que aceptar los Términos y la Política de privacidad.";

const LARGO_NOMBRE = { min: 2, max: 80 } as const; // el mismo de `NombrePersona` en la API
const MENSAJE_LARGO_NOMBRE = `Escribe tu nombre: entre ${LARGO_NOMBRE.min} y ${LARGO_NOMBRE.max} letras.`;
const MENSAJE_FORMA_NOMBRE = "Escribe solo tu nombre, sin enlaces, correos ni saltos de línea.";

/** El nombre va en correos que salen a una dirección sin comprobar: sin tope ni enlaces, cualquiera mandaría su texto desde Abasto. */
export function problemaDeNombre(nombre: string): string | null {
  const limpio = nombre.trim();
  if (limpio.length < LARGO_NOMBRE.min || limpio.length > LARGO_NOMBRE.max) return MENSAJE_LARGO_NOMBRE;
  // Un enlace, un correo o algo con forma de dominio («sitio.cl»); «J. Pérez» y «María P.» valen.
  return /[\p{Cc}\p{Cf}@/\\<>]|www\.|[\p{L}\p{N}]\.[\p{L}]{2,}/iu.test(limpio) ? MENSAJE_FORMA_NOMBRE : null;
}

/** La contraseña (06 RF-SEG-013.CA1) y la aceptación de los términos (01 RF-PLAT-001.CA5) del registro. */
function validarRegistro(datos: Record<string, unknown>, correo: string | null): CampoInvalido[] {
  const campos: CampoInvalido[] = [];
  const nombre = typeof datos.name === "string" && datos.name.trim() !== "" ? problemaDeNombre(datos.name) : null;
  if (nombre !== null) campos.push({ campo: "name", codigo: "FUERA_DE_RANGO", mensaje: nombre });
  const clave = datos.password;
  const problema = typeof clave === "string" ? problemaDeContrasena(clave, correo ?? "") : mensajeContrasena();
  if (problema !== null) {
    campos.push({ campo: "password", codigo: typeof clave === "string" ? "FUERA_DE_RANGO" : "REQUERIDO", mensaje: problema });
  }
  if (datos.acepta_terminos !== true) campos.push({ campo: "acepta_terminos", codigo: "REQUERIDO", mensaje: MENSAJE_TERMINOS });
  return campos;
}

export function crearManejador(
  auth: AuthAbasto,
  config: ConfiguracionAuth,
  dependencias: DependenciasAuth,
): (peticion: Request) => Promise<Response> {
  const proveedores = proveedoresActivos(config);

  /**
   * La cookie de quien repite el registro: prueba la contraseña solo si la cuenta sigue sin confirmar y es la misma que ya tiene.
   * Siempre compara o hashea, para que la demora no diga en qué estado está la cuenta.
   */
  async function cookieDeRepetido(fila: { id: string; emailVerified: boolean }, clave: string): Promise<string> {
    const { password } = await auth.$context;
    const hash = fila.emailVerified ? null : await hashDeContrasena(dependencias.pool, fila.id);
    if (hash === null) await password.hash(clave);
    const misma = hash !== null && (await password.verify({ hash, password: clave }));
    return cookieDeRegistro(dependencias.pool, config, misma ? fila.id : null);
  }

  async function registrar(peticion: Request, solicitudId: string): Promise<Response> {
    const texto = await peticion.text();
    let cuerpo: unknown = null;
    try {
      cuerpo = JSON.parse(texto);
    } catch {
      cuerpo = null;
    }
    const datos = typeof cuerpo === "object" && cuerpo !== null && !Array.isArray(cuerpo) ? (cuerpo as Record<string, unknown>) : {};
    const valido = cuerpoDeRegistroValido(cuerpo);
    const correo = valido === null ? null : (valido.email as string);
    // Antes de mirar si el correo existe: así los errores de validación tampoco distinguen una cuenta de otra (decisión 14.4).
    const campos = validarRegistro(datos, correo);
    if (campos.length > 0) return respuestaError(422, "VALIDACION", { solicitudId, campos });
    // `acepta_terminos` no es un campo de Better Auth: se quita y `databaseHooks.user.create.before` fija la versión (decisión 14.15).
    const paraBetterAuth: Record<string, unknown> = { ...(valido ?? datos) };
    delete paraBetterAuth.acepta_terminos;
    const textoParaBetterAuth = valido === null && Object.keys(datos).length === 0 ? texto : JSON.stringify(paraBetterAuth);
    if (correo !== null) {
      const existe = await dependencias.pool.query<{ id: string; emailVerified: boolean }>(
        'SELECT id, "emailVerified" FROM "user" WHERE email = $1',
        [correo],
      );
      if (existe.rows.length > 0) {
        // No se llama a Better Auth para crear nada, pero la regla de tasa por IP de la ruta se cuenta igual (con un cuerpo vacío que
        // Better Auth rechaza sin tocar la base): si no, el 429 distinguiría a los correos nuevos de los existentes.
        const conteo = await auth.handler(conIp(new Request(peticion.url, { method: "POST", headers: peticion.headers, body: "{}" }), "{}"));
        if (conteo.status === ESTADO_DEMASIADAS) return traducirRespuestaAuth(conteo, solicitudId);
        if (await puedeEnviarCorreoCuenta(dependencias.pool, "correo-cuenta", correo)) {
          await dependencias.correo.enviar({
            plantilla: "ya_tienes_cuenta",
            destinatario: correo,
            datos: { enlace_entrar: `${config.urlWeb}/entrar`, enlace_recuperar: `${config.urlWeb}/recuperar-contrasena` },
          });
        }
        return respuestaDeRegistro(await cookieDeRepetido(existe.rows[0], paraBetterAuth.password as string));
      }
    }
    const respuesta = await auth.handler(conIp(peticion, textoParaBetterAuth));
    if (respuesta.ok) {
      const { rows } = await dependencias.pool.query<{ id: string }>('SELECT id FROM "user" WHERE email = $1', [correo]);
      return respuestaDeRegistro(await cookieDeRegistro(dependencias.pool, config, rows[0]?.id ?? null));
    }
    if ((await codigoDeBetterAuth(respuesta))?.startsWith(CODIGO_USUARIO_EXISTENTE)) {
      return respuestaDeRegistro(await cookieDeRegistro(dependencias.pool, config, null));
    }
    return traducirRespuestaAuth(respuesta, solicitudId);
  }

  return async (peticion) => {
    const solicitudId = peticion.headers.get(CABECERA_SOLICITUD) ?? nuevaSolicitud();
    const { pathname } = new URL(peticion.url);
    const ruta = pathname.startsWith(`${PREFIJO_RUTA}/`) ? pathname.slice(PREFIJO_RUTA.length) : null;
    const permitida = ruta === null ? null : rutaPermitida(peticion.method, ruta, { proveedores });
    // (1) Lista cerrada: nada fuera de ella llega a Better Auth (decisión 14.1).
    if (permitida === null) return respuestaError(404, "NO_ENCONTRADO", { solicitudId });
    // (2) Toda escritura exige el Origin de la web (decisión 14.18).
    if (peticion.method !== "GET" && peticion.headers.get("origin") !== config.urlWeb) {
      return respuestaError(403, "SIN_PERMISO", { solicitudId, detalle: { accion: "origen_no_permitido" } });
    }
    try {
      if (permitida.nombre === "signUpEmail") return await registrar(peticion, solicitudId);
      // `sign-in/social` solo por el camino con redirección (state y PKCE): sin `idToken`, `scopes` ni otros campos (rutas.ts). Solo
      // JSON, y a Better Auth le llega el mismo texto que se revisó, así no lee otra cosa por otro Content-Type.
      let textoRevisado: string | undefined;
      if (permitida.nombre === "signInSocial") {
        const tipo = (peticion.headers.get("content-type") ?? "").split(";")[0].trim().toLowerCase();
        const texto = await peticion.clone().text();
        let cuerpo: unknown = null;
        try {
          cuerpo = JSON.parse(texto);
        } catch {
          cuerpo = null;
        }
        if (tipo !== "application/json" || !cuerpoSocialPermitido(cuerpo, proveedores)) {
          return respuestaError(400, "VALIDACION", { solicitudId, detalle: { accion: "solo_flujo_con_redireccion" } });
        }
        textoRevisado = texto;
      }
      const respuesta = await auth.handler(conIp(peticion, textoRevisado));
      // Una cuenta de Google o Microsoft sin correo verificado no entra ni crea nada (06 RF-SEG-013.CA2): vuelve a la pantalla de entrada con el
      // código (01 RF-PLAT-002.CA4). Better Auth lo contesta con 401 porque `mapProfileToUser` lanza fuera de su tramo de redirección.
      if (permitida.nombre === "callbackOAuth" && (await codigoDeBetterAuth(respuesta)) === CODIGO_PROVEEDOR_SIN_VERIFICAR) {
        return Response.redirect(`${config.urlWeb}/entrar?error=${CODIGO_PROVEEDOR_SIN_VERIFICAR}`, 302);
      }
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
  // `user-agent` también: el gancho `after` lo usa para la huella del dispositivo nuevo (proto/correos).
  for (const nombre of ["cookie", CABECERA_IP, CABECERA_SOLICITUD, "user-agent"]) {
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
