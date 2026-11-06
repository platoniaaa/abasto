// Proveedor de Google simulado para las pruebas (D17): no sale a Internet ni usa credenciales reales. Espía `globalThis.fetch` y
// responde las tres direcciones de Google que usa Better Auth con un `id_token` RS256 firmado con una clave generada al vuelo.
import { generateKeyPairSync, randomBytes, sign } from "node:crypto";

export const CLAIMS_POR_DEFECTO = { sub: "1000000000001", email_verified: true, name: "Persona Google Prueba" };

export const TOKENS_SIMULADOS = {
  access_token: "token-de-acceso-simulado-t14", // gitleaks:allow (valor sintético de prueba)
  refresh_token: "token-de-refresco-simulado-t14", // gitleaks:allow (valor sintético de prueba)
};

const URL_TOKEN = "https://oauth2.googleapis.com/token";
const URL_CLAVES = "https://www.googleapis.com/oauth2/v3/certs";
const URL_PERFIL = "https://openidconnect.googleapis.com/v1/userinfo";
const AUDIENCIA = "id-simulado";
const SEGUNDOS_POR_HORA = 3600;
const BYTES_DEL_KID = 6;

const base64url = (datos: Buffer | string) => Buffer.from(datos).toString("base64url");

function direccionDe(entrada: Parameters<typeof fetch>[0]): string {
  if (typeof entrada === "string") return entrada;
  return entrada instanceof URL ? entrada.href : entrada.url;
}

function json(cuerpo: unknown): Response {
  return new Response(JSON.stringify(cuerpo), { status: 200, headers: { "Content-Type": "application/json" } });
}

export function simularGoogle(claims: { email: string } & Partial<typeof CLAIMS_POR_DEFECTO>): { restaurar(): void; idToken: string } {
  const { publicKey, privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
  const kid = randomBytes(BYTES_DEL_KID).toString("hex");
  const ahora = Math.floor(Date.now() / 1000);
  const datos = {
    ...CLAIMS_POR_DEFECTO,
    ...claims,
    iss: "https://accounts.google.com",
    aud: AUDIENCIA,
    iat: ahora,
    exp: ahora + SEGUNDOS_POR_HORA,
  };
  const cabecera = base64url(JSON.stringify({ alg: "RS256", typ: "JWT", kid }));
  const cuerpo = base64url(JSON.stringify(datos));
  const firma = sign("sha256", Buffer.from(`${cabecera}.${cuerpo}`), privateKey);
  const idToken = `${cabecera}.${cuerpo}.${base64url(firma)}`;
  const jwk = { ...publicKey.export({ format: "jwk" }), kid, alg: "RS256", use: "sig" };

  const original = globalThis.fetch;
  globalThis.fetch = (async (entrada: Parameters<typeof fetch>[0], init?: RequestInit) => {
    const direccion = direccionDe(entrada).split("?")[0];
    if (direccion === URL_TOKEN) {
      return json({ ...TOKENS_SIMULADOS, id_token: idToken, token_type: "Bearer", expires_in: SEGUNDOS_POR_HORA, scope: "openid email profile" });
    }
    if (direccion === URL_CLAVES) return json({ keys: [jwk] });
    if (direccion === URL_PERFIL) {
      return json({ sub: datos.sub, email: datos.email, email_verified: datos.email_verified, name: datos.name });
    }
    return original(entrada, init);
  }) as typeof fetch;

  return {
    idToken,
    restaurar() {
      globalThis.fetch = original;
    },
  };
}
