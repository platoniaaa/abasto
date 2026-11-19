// Configuración de Better Auth desde el entorno (06 RF-SEG-009, RF-SEG-010.CA2, RF-ARQ-001.CA5). Los errores nombran la variable y
// nunca su valor.
import { type Ambiente, esAmbiente } from "../ambiente";

export type ConfiguracionAuth = {
  ambiente: Ambiente;
  urlWeb: string;
  secreto: string;
  bdWebUrl: string;
  urlApi: string;
  google: { clientId: string; clientSecret: string } | null;
  /** Fuerza el límite de tasa aunque el ambiente sea `local` (las pruebas de RF-SEG-017 lo encienden). */
  limiteTasa?: boolean;
};

/** Largo mínimo del `secret` de Better Auth. */
export const LARGO_MIN_SECRETO = 32;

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

/** Lee `ABASTO_AMBIENTE`, `BETTER_AUTH_URL`, `BETTER_AUTH_SECRET`, `BD_WEB_URL`, `API_URL` y, juntas, las dos de Google (D17). */
export function leerConfiguracionAuth(entorno: Entorno): ConfiguracionAuth {
  const ambiente = exigir(entorno, "ABASTO_AMBIENTE");
  if (!esAmbiente(ambiente)) throw new Error("La variable de entorno ABASTO_AMBIENTE no es válida");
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
  const clientId = valor(entorno, "GOOGLE_CLIENT_ID");
  const clientSecret = valor(entorno, "GOOGLE_CLIENT_SECRET");
  if ((clientId === undefined) !== (clientSecret === undefined)) {
    const falta = clientId === undefined ? "GOOGLE_CLIENT_ID" : "GOOGLE_CLIENT_SECRET";
    throw new Error(`Las variables GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET van juntas: falta ${falta}`);
  }
  const google = clientId !== undefined && clientSecret !== undefined ? { clientId, clientSecret } : null;
  return { ambiente, urlWeb, secreto, bdWebUrl, urlApi, google };
}

/**
 * La cookie lleva `Secure` y el prefijo `__Secure-` solo en pruebas y producción (HTTPS). En `local` y `ci` la web corre en
 * `http://localhost:3000` y WebKit no guarda cookies `Secure` sobre `http` (decisión 14.9).
 */
export function cookiesSeguras(ambiente: Ambiente): boolean {
  return ambiente === "pruebas" || ambiente === "produccion";
}
