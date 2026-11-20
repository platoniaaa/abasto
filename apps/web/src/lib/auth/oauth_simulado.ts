// Proveedor OAuth simulado de la propia web, SOLO en ambiente local (ABASTO_OAUTH_SIMULADO=1): deja probar «Continuar con Google» y
// «Continuar con Microsoft» sin cuentas reales y sin salir a Internet. Usa el plugin genericOAuth de Better Auth con el mismo id del
// proveedor, así el flujo pasa por las mismas rutas (`/sign-in/social`, `/callback/:id`), el mismo `state` y el mismo PKCE. El
// «servidor» es la pantalla /oauth-simulado: firma con el secreto de la web un código que lleva el correo, el challenge PKCE y la URI
// de retorno; el canje lo comprueba todo.
// TODO(definitiva): solo para local; nunca se registra en pruebas ni producción (lo prueban configuracion_auth.test y oauth_simulado.test).
import { createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";

import { APIError } from "better-auth/api";

import { type ConfiguracionAuth, oauthSimuladoPermitido } from "./configuracion_auth";
import { CODIGO_PROVEEDOR_SIN_VERIFICAR } from "./errores";
import { ALCANCES_OAUTH, NOMBRE_PROVEEDOR, type Proveedor, esProveedor, proveedoresSimulados } from "./proveedores";

export const CAMPOS_AUTORIZACION = ["client_id", "redirect_uri", "state", "code_challenge", "code_challenge_method", "response_type"] as const;
export const RUTA_AUTORIZAR_SIMULADO = "/oauth-simulado";
const VIGENCIA_CODIGO_MS = 120_000;
const CONTEXTO_FIRMA = "abasto-oauth-simulado:";

export type ReclamosSimulados = {
  p: Proveedor;
  sub: string;
  email: string;
  name: string;
  verificado: boolean;
  cc: string;
  ru: string;
  exp: number;
};

export const clienteSimulado = (p: Proveedor) => `abasto-local-${p}`;

export function uriDeRetorno(config: ConfiguracionAuth, p: Proveedor): string {
  return `${config.urlWeb}/api/auth/callback/${p}`;
}

function firmar(secreto: string, cuerpo: string): string {
  return createHmac("sha256", secreto).update(CONTEXTO_FIRMA + cuerpo).digest("base64url");
}

export function firmarCodigo(secreto: string, reclamos: ReclamosSimulados): string {
  const cuerpo = Buffer.from(JSON.stringify(reclamos)).toString("base64url");
  return `${cuerpo}.${firmar(secreto, cuerpo)}`;
}

/** Devuelve los reclamos si la firma es válida y el código no venció; si no, `null`. */
export function leerCodigo(secreto: string, codigo: string, ahora = Date.now()): ReclamosSimulados | null {
  const [cuerpo, firma, ...resto] = codigo.split(".");
  if (!cuerpo || !firma || resto.length > 0) return null;
  const esperada = Buffer.from(firmar(secreto, cuerpo));
  const recibida = Buffer.from(firma);
  if (esperada.length !== recibida.length || !timingSafeEqual(esperada, recibida)) return null;
  try {
    const r = JSON.parse(Buffer.from(cuerpo, "base64url").toString("utf8")) as ReclamosSimulados;
    if (!esProveedor(r.p) || typeof r.exp !== "number" || r.exp < ahora) return null;
    return r;
  } catch {
    return null;
  }
}

export function challengeDe(verificador: string): string {
  return createHash("sha256").update(verificador).digest("base64url");
}

/** El sujeto estable de la persona simulada: el mismo correo da la misma cuenta del proveedor. */
export function sujetoDe(p: Proveedor, correo: string): string {
  return `sim-${p}-${createHash("sha256").update(correo.trim().toLowerCase()).digest("hex").slice(0, 24)}`;
}

export type SolicitudAutorizacion = { proveedor: Proveedor; redirectUri: string; state: string; codeChallenge: string };

/**
 * Valida lo que llega a /oauth-simulado: simulado activo, `response_type=code`, PKCE S256, el cliente simulado y una URI de retorno
 * que sea exactamente la de la propia web para un proveedor simulado (sin redirecciones abiertas).
 */
export function validarAutorizacion(config: ConfiguracionAuth, q: Record<string, string | undefined>): SolicitudAutorizacion | null {
  if (!oauthSimuladoPermitido(config.ambiente)) return null;
  const proveedor = proveedoresSimulados(config).find((p) => uriDeRetorno(config, p) === q.redirect_uri);
  if (!proveedor || q.response_type !== "code" || q.code_challenge_method !== "S256") return null;
  if (!q.state || !q.code_challenge || q.client_id !== clienteSimulado(proveedor)) return null;
  return { proveedor, redirectUri: uriDeRetorno(config, proveedor), state: q.state, codeChallenge: q.code_challenge };
}

/** La URL de vuelta a Better Auth con el código firmado. */
export function emitirCodigo(
  config: ConfiguracionAuth,
  s: SolicitudAutorizacion,
  persona: { correo: string; nombre: string; verificado: boolean },
): string {
  const email = persona.correo.trim().toLowerCase();
  const codigo = firmarCodigo(config.secreto, {
    p: s.proveedor,
    sub: sujetoDe(s.proveedor, email),
    email,
    name: persona.nombre.trim() || email,
    verificado: persona.verificado,
    cc: s.codeChallenge,
    ru: s.redirectUri,
    exp: Date.now() + VIGENCIA_CODIGO_MS,
  });
  const url = new URL(s.redirectUri);
  url.searchParams.set("code", codigo);
  url.searchParams.set("state", s.state);
  return url.toString();
}

/** La configuración de genericOAuth para los proveedores simulados (lista vacía fuera de local o sin la marca). */
export function configuracionGenericaSimulada(config: ConfiguracionAuth) {
  if (!oauthSimuladoPermitido(config.ambiente)) return [];
  return proveedoresSimulados(config).map((p) => ({
    providerId: p,
    name: `${NOMBRE_PROVEEDOR[p]} (simulado)`,
    clientId: clienteSimulado(p),
    clientSecret: randomBytes(16).toString("hex"),
    authorizationUrl: `${config.urlWeb}${RUTA_AUTORIZAR_SIMULADO}`,
    scopes: ALCANCES_OAUTH,
    pkce: true,
    async getToken({ code, codeVerifier, redirectURI }: { code: string; codeVerifier?: string; redirectURI: string }) {
      const r = leerCodigo(config.secreto, code);
      if (!r || r.p !== p || r.ru !== redirectURI || !codeVerifier || challengeDe(codeVerifier) !== r.cc) {
        throw new Error("Código simulado inválido");
      }
      return { accessToken: code, tokenType: "Bearer" };
    },
    async getUserInfo(tokens: { accessToken?: string }) {
      const r = tokens.accessToken ? leerCodigo(config.secreto, tokens.accessToken) : null;
      if (!r || r.p !== p) return null;
      return { id: r.sub, email: r.email, emailVerified: r.verificado, name: r.name };
    },
    mapProfileToUser(perfil: { emailVerified?: boolean }) {
      if (perfil.emailVerified !== true) {
        throw new APIError("UNAUTHORIZED", { code: CODIGO_PROVEEDOR_SIN_VERIFICAR, message: "Provider email not verified" });
      }
      return {};
    },
  }));
}
