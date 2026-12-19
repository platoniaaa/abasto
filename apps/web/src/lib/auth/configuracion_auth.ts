// Configuración de Better Auth desde el entorno (06 RF-SEG-009, RF-SEG-010.CA2, RF-ARQ-001.CA5). Los errores nombran la variable y
// nunca su valor.
import { type Ambiente, esAmbiente } from "../ambiente";

export type ClienteOAuth = { clientId: string; clientSecret: string };

export type ConfiguracionAuth = {
  ambiente: Ambiente;
  urlWeb: string;
  secreto: string;
  bdWebUrl: string;
  urlApi: string;
  google: ClienteOAuth | null;
  /** Microsoft Entra ID (cuentas de trabajo y personales con `common`); apagado sin sus dos variables. */
  microsoft?: (ClienteOAuth & { tenantId: string }) | null;
  /** Proveedor OAuth simulado de la propia web: solo `local` y con `ABASTO_OAUTH_SIMULADO=1`. */
  oauthSimulado?: boolean;
  /** Fuerza el límite de tasa aunque el ambiente sea `local` (las pruebas de RF-SEG-017 lo encienden). */
  limiteTasa?: boolean;
};

/** Largo mínimo del `secret` de Better Auth. */
export const LARGO_MIN_SECRETO = 32;
export const TENANT_MICROSOFT_POR_DEFECTO = "common";
const TENANT_VALIDO = /^[A-Za-z0-9.-]{1,64}$/;

type Entorno = Record<string, string | undefined>;

function valor(entorno: Entorno, nombre: string): string | undefined {
  const texto = entorno[nombre]?.trim();
  return texto ? texto : undefined;
}

function exigir(entorno: Entorno, nombre: string): string {
  const texto = valor(entorno, nombre);
  if (texto === undefined) throw new Error(`Falta la variable de entorno ${nombre}`);
  return texto;
}

function cliente(entorno: Entorno, prefijo: "GOOGLE" | "MICROSOFT"): ClienteOAuth | null {
  const id = `${prefijo}_CLIENT_ID`;
  const sec = `${prefijo}_CLIENT_SECRET`;
  const clientId = valor(entorno, id);
  const clientSecret = valor(entorno, sec);
  if ((clientId === undefined) !== (clientSecret === undefined)) {
    throw new Error(`Las variables ${id} y ${sec} van juntas: falta ${clientId === undefined ? id : sec}`);
  }
  return clientId !== undefined && clientSecret !== undefined ? { clientId, clientSecret } : null;
}

/** El simulado nunca vale fuera de `local`: pedirlo en otro ambiente es un error de arranque, no se ignora. */
export function oauthSimuladoPermitido(ambiente: Ambiente): boolean {
  return ambiente === "local";
}

/** Lee `ABASTO_AMBIENTE`, `BETTER_AUTH_URL`, `BETTER_AUTH_SECRET`, `BD_WEB_URL`, `API_URL` y, juntas, las de Google y Microsoft. */
export function leerConfiguracionAuth(entorno: Entorno): ConfiguracionAuth {
  const ambiente = exigir(entorno, "ABASTO_AMBIENTE");
  if (!esAmbiente(ambiente)) throw new Error("La variable de entorno ABASTO_AMBIENTE no es válida");
  // `local` abre /entrar-local, /dev y el correo de mentira: en Vercel (pruebas o producción) nunca puede quedar así.
  if (ambiente === "local" && valor(entorno, "VERCEL") !== undefined) throw new Error("ABASTO_AMBIENTE=local no se puede usar en Vercel");
  const urlWeb = exigir(entorno, "BETTER_AUTH_URL");
  const secreto = exigir(entorno, "BETTER_AUTH_SECRET");
  const bdWebUrl = exigir(entorno, "BD_WEB_URL");
  const urlApi = exigir(entorno, "API_URL");
  if (secreto.length < LARGO_MIN_SECRETO) {
    throw new Error(`La variable de entorno BETTER_AUTH_SECRET debe tener al menos ${LARGO_MIN_SECRETO} caracteres`);
  }
  if (cookiesSeguras(ambiente) && !urlWeb.startsWith("https://")) {
    throw new Error("La variable de entorno BETTER_AUTH_URL debe usar https en pruebas y producción");
  }
  const google = cliente(entorno, "GOOGLE");
  const ms = cliente(entorno, "MICROSOFT");
  const tenantId = valor(entorno, "MICROSOFT_TENANT_ID") ?? TENANT_MICROSOFT_POR_DEFECTO;
  if (!TENANT_VALIDO.test(tenantId)) throw new Error("La variable de entorno MICROSOFT_TENANT_ID no es válida");
  const microsoft = ms ? { ...ms, tenantId } : null;
  const pideSimulado = valor(entorno, "ABASTO_OAUTH_SIMULADO") === "1";
  if (pideSimulado && !oauthSimuladoPermitido(ambiente)) {
    throw new Error("La variable de entorno ABASTO_OAUTH_SIMULADO solo vale en el ambiente local");
  }
  // Segunda barrera: aunque un servidor desplegado quede por error con `ABASTO_AMBIENTE=local`, el simulado exige que la web corra en localhost.
  if (pideSimulado && !/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(urlWeb)) {
    throw new Error("La variable de entorno ABASTO_OAUTH_SIMULADO solo vale con BETTER_AUTH_URL en localhost");
  }
  return { ambiente, urlWeb, secreto, bdWebUrl, urlApi, google, microsoft, oauthSimulado: pideSimulado };
}

/**
 * La cookie lleva `Secure` y el prefijo `__Secure-` solo en pruebas y producción (HTTPS). En `local` y `ci` la web corre en
 * `http://localhost:3000` y WebKit no guarda cookies `Secure` sobre `http` (decisión 14.9).
 */
export function cookiesSeguras(ambiente: Ambiente): boolean {
  return ambiente === "pruebas" || ambiente === "produccion";
}
