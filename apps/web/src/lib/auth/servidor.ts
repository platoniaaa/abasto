import "server-only";

// Better Auth en el servidor de la web (06 RF-SEG-009, RF-SEG-010, RF-ARQ-005). Es la única configuración que corre: `esquema.ts`
// solo genera el DDL. Los plugins y los campos adicionales son los mismos que los de `esquema.ts`, sin `twoFactor` (C3).
import { randomUUID } from "node:crypto";

import { betterAuth } from "better-auth";
import { nextCookies } from "better-auth/next-js";
import { admin, jwt, organization } from "better-auth/plugins";
import { Pool, types } from "pg";

import { CAMPOS_ADICIONALES } from "./campos";
import { CLAVES_AUTH } from "./claves_auth.generado";
import { type ConfiguracionAuth, leerConfiguracionAuth } from "./configuracion_auth";
import { type AdaptadorCorreoWeb, adaptadorCorreoDelEntorno, correoDeVerificacion } from "./correo_auth";
import { puedeEnviarCorreoCuenta, REGLAS_TASA_BETTER_AUTH } from "./tasa";

export type DependenciasAuth = { pool: Pool; correo: AdaptadorCorreoWeb };

export const AUDIENCIA_API = "abasto-api";

// Tope de 06 RF-SEG-013.CA1. La Tarea 14c lo mueve a `contrasena.ts` (`LARGO_MAX_CONTRASENA`) junto con las demás reglas de la contraseña.
const LARGO_MAX_CONTRASENA = 128;
const TIPO_INT8 = 20;
const RUTA_REENVIO_VERIFICACION = "/send-verification-email";
const SEGUNDOS_POR_MINUTO = 60;
const SEGUNDOS_POR_HORA = 3600;
const SEGUNDOS_POR_DIA = 86400;

/** Lo que lleva el token para la API (06 RF-ARQ-005.CA1, con `reauth_en` en lugar de `mfa` y `mfa_en`, D15). */
export type PayloadToken = { sid: string; emp: string | null; sa: boolean; reauth_en: number | null; jti: string };

/** `reauth_en` es un NumericDate (segundos Unix enteros, RFC 7519, como `iat`) o `null`; `jti` es un UUID v4 (decisión 14.14). */
export function payloadDelToken(
  usuario: { role?: string | null },
  sesion: { id: string; activeOrganizationId?: string | null; reautenticado_en?: Date | null },
): PayloadToken {
  const reautenticado = sesion.reautenticado_en ? new Date(sesion.reautenticado_en) : null;
  return {
    sid: sesion.id,
    emp: sesion.activeOrganizationId ?? null,
    sa: usuario.role === "admin",
    reauth_en: reautenticado ? Math.floor(reautenticado.getTime() / 1000) : null,
    jti: randomUUID(),
  };
}

/**
 * El pool de `abasto_auth`. El esquema `better_auth` va por la conexión y no es un dato de contexto (decisión 14.20); node-postgres
 * solo usa sentencias preparadas con nombre cuando la consulta trae `name`, y el adaptador de Better Auth no lo pone (06 RF-ARQ-006.CA2).
 */
export function crearPoolAuth(config: ConfiguracionAuth): Pool {
  return new Pool({
    connectionString: config.bdWebUrl,
    options: "-c search_path=better_auth",
    application_name: "abasto-web",
    // `"rateLimit"."lastRequest"` es bigint y node-postgres lo entrega como texto; Better Auth 1.7.10 suma ese valor a la ventana al
    // calcular `Retry-After` y, con texto, concatena y devuelve un número de 15 cifras. Los bigint de `better_auth` caben en un número.
    types: { getTypeParser: (oid, formato) => (oid === TIPO_INT8 ? (valor: string) => Number(valor) : types.getTypeParser(oid, formato)) },
  });
}

export function crearAuth(config: ConfiguracionAuth, dependencias: DependenciasAuth) {
  return betterAuth({
    baseURL: config.urlWeb,
    secret: config.secreto,
    database: dependencias.pool,
    trustedOrigins: [config.urlWeb],
    // Los errores que Better Auth redirige (p. ej. un enlace caducado) llegan a /entrar con ?error= (decisión 14.2); /api/auth/error está cerrada.
    onAPIError: { errorURL: `${config.urlWeb}/entrar` },
    emailAndPassword: {
      enabled: true,
      requireEmailVerification: true,
      minPasswordLength: CLAVES_AUTH.contrasena_largo_min,
      maxPasswordLength: LARGO_MAX_CONTRASENA,
      resetPasswordTokenExpiresIn: CLAVES_AUTH.recuperacion_contrasena_vigencia_minutos * SEGUNDOS_POR_MINUTO,
      revokeSessionsOnPasswordReset: true,
    },
    emailVerification: {
      sendOnSignUp: true,
      expiresIn: CLAVES_AUTH.verificacion_correo_vigencia_horas * SEGUNDOS_POR_HORA,
      async sendVerificationEmail({ user, url }, request) {
        // El reenvío pedido por la persona cuenta por destinatario (decisión 14.6); la verificación que sale con el registro no cuenta.
        if (request && new URL(request.url).pathname.endsWith(RUTA_REENVIO_VERIFICACION)) {
          if (!(await puedeEnviarCorreoCuenta(dependencias.pool, "correo-cuenta", user.email))) return;
        }
        await dependencias.correo.enviar(correoDeVerificacion(user, url, CLAVES_AUTH.verificacion_correo_vigencia_horas));
      },
    },
    rateLimit: { enabled: true, storage: "database", customRules: REGLAS_TASA_BETTER_AUTH },
    user: { additionalFields: CAMPOS_ADICIONALES.user },
    session: {
      additionalFields: CAMPOS_ADICIONALES.session,
      expiresIn: CLAVES_AUTH.sesion_vigencia_dias_corridos * SEGUNDOS_POR_DIA,
      updateAge: SEGUNDOS_POR_DIA,
      cookieCache: { enabled: false },
    },
    databaseHooks: {
      user: {
        create: {
          // El correo se compara siempre en minúsculas y sin espacios.
          before: async (usuario) => ({ data: { ...usuario, email: usuario.email.trim().toLowerCase() } }),
        },
      },
      session: {
        create: {
          // D15: toda sesión nueva cuenta como reautenticada (acaba de escribir su contraseña o de volver con Google).
          before: async (sesion) => ({ data: { ...sesion, reautenticado_en: new Date() } }),
        },
      },
    },
    plugins: [
      organization({ allowUserToCreateOrganization: false, disableOrganizationDeletion: true }),
      admin({ adminRoles: ["admin"], defaultRole: "user" }),
      jwt({
        jwks: { keyPairConfig: { alg: "EdDSA", crv: "Ed25519" } },
        jwt: {
          issuer: config.urlWeb,
          audience: AUDIENCIA_API,
          expirationTime: `${CLAVES_AUTH.jwt_api_vigencia_minutos}m`,
          definePayload: ({ user, session }) => payloadDelToken({ role: user.role }, session),
        },
        // 06 RF-ARQ-005.CA2: `get-session` no devuelve la cabecera `set-auth-jwt`; el token se pide con `auth.api.getToken` (decisión 14.1).
        disableSettingJwtHeader: true,
      }),
      nextCookies(),
    ],
  });
}

export type AuthAbasto = ReturnType<typeof crearAuth>;

let instancia: { auth: AuthAbasto; config: ConfiguracionAuth; dependencias: DependenciasAuth } | null = null;

/** Perezosa: lee `process.env` en la primera llamada y nunca al importar, para que `next build` no necesite base. */
export function obtenerAuth(): { auth: AuthAbasto; config: ConfiguracionAuth; dependencias: DependenciasAuth } {
  if (instancia === null) {
    const config = leerConfiguracionAuth(process.env);
    const dependencias = { pool: crearPoolAuth(config), correo: adaptadorCorreoDelEntorno(process.env) };
    instancia = { auth: crearAuth(config, dependencias), config, dependencias };
  }
  return instancia;
}
