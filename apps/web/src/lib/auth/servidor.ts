import "server-only";

// Better Auth en el servidor de la web (06 RF-SEG-009, RF-SEG-010, RF-ARQ-005). Es la única configuración que corre: `esquema.ts`
// solo genera el DDL. Los plugins y los campos adicionales son los mismos que los de `esquema.ts`, con `twoFactor` desde B10.
import { randomUUID } from "node:crypto";

import { betterAuth } from "better-auth";
import { APIError, createAuthMiddleware, getSessionFromCtx, isAPIError } from "better-auth/api";
import { deleteSessionCookie } from "better-auth/cookies";
import { generateRandomString } from "better-auth/crypto";
import { nextCookies } from "better-auth/next-js";
import { admin, genericOAuth, getJwtToken, jwt, type JwtOptions, organization, twoFactor } from "better-auth/plugins";
import { Pool, types } from "pg";

import { cuentaBloqueada, limpiarIntentos, registrarFalloDeSesion, registrarIntentoFallido, sesionBloqueada } from "./bloqueo";
import { CAMPOS_ADICIONALES } from "./campos";
import { guardarEnlaceLocal } from "./enlace_local";
import { conexionConCa } from "./ssl_bd";
import { CLAVES_AUTH } from "./claves_auth.generado";
import { type ConfiguracionAuth, cookiesSeguras, leerConfiguracionAuth } from "./configuracion_auth";
import { codigoProblemaDeContrasena, LARGO_MAX_CONTRASENA, mensajeDelProblema } from "./contrasena";
import { VERSION_LEGAL } from "../../legal/modelo";
import { anotarDispositivo } from "./dispositivo";
import { type AdaptadorCorreoWeb, adaptadorCorreoDelEntorno, correoDeVerificacion } from "./correo_auth";
import { CODIGO_PROVEEDOR_SIN_VERIFICAR } from "./errores";
import { configuracionGenericaSimulada } from "./oauth_simulado";
import { ALCANCES_OAUTH, correoMicrosoftVerificado } from "./proveedores";
import { claveElegidaAqui } from "./prueba_registro";
import { RUTA_CODIGO_AL_ENTRAR } from "./segunda_clave";
import { puedeEnviarCorreoCuenta, REGLAS_TASA_BETTER_AUTH } from "./tasa";

export type DependenciasAuth = { pool: Pool; correo: AdaptadorCorreoWeb };

export const AUDIENCIA_API = "abasto-api";

const TIPO_INT8 = 20;
const RUTA_REENVIO_VERIFICACION = "/send-verification-email";
const RUTA_INGRESO = "/sign-in/email";
const RUTA_REGISTRO = "/sign-up/email";
const RUTA_CAMBIO_CONTRASENA = "/change-password";
/** Activar la segunda clave compara la contraseña: cuenta en el bloqueo 14.8 como el cambio de contraseña (tercera vuelta, #3). */
const RUTA_ACTIVAR_SEGUNDA_CLAVE = "/two-factor/enable";
const RUTA_RESTABLECER = "/reset-password";
/** Las rutas de Better Auth que verifican un código de la segunda clave (TOTP o de respaldo). */
const RUTAS_CODIGO_SEGUNDA_CLAVE = new Set(["/two-factor/verify-totp", "/two-factor/verify-backup-code"]);
/**
 * Revisión #3 (12-12-2026): lo que una sesión con la segunda clave activa no puede hacer mientras no escriba el código. Sin esto,
 * `generate-backup-codes` (pide solo la contraseña) daba códigos de respaldo nuevos y con uno se saltaba el celular.
 */
export const RUTAS_QUE_PIDEN_EL_CODIGO = new Set([
  "/two-factor/generate-backup-codes",
  "/two-factor/view-backup-codes",
  "/two-factor/get-totp-uri",
  "/two-factor/enable",
  "/two-factor/disable",
  "/change-password",
  "/change-email",
  "/update-user",
  "/delete-user",
  "/link-social",
  "/unlink-account",
  "/list-sessions",
  "/revoke-session",
  "/revoke-sessions",
  "/revoke-other-sessions",
]);
/** La cookie firmada del desafío del plugin `two-factor` (`TWO_FACTOR_COOKIE_NAME`) y su duración por defecto (10 minutos). */
const COOKIE_DESAFIO_SEGUNDA_CLAVE = "two_factor";
const SEGUNDOS_DESAFIO_SEGUNDA_CLAVE = 600;
/**
 * Las rutas que abren una sesión nueva (no las que solo la renuevan o cambian la empresa activa): anotan el dispositivo. Con la
 * segunda clave (B10) la sesión nace al verificar el código, así que esas dos también cuentan.
 */
/** Revisión #12: la vuelta de Google o Microsoft (`/callback/:id`, también `/oauth2/callback/:id`) abre sesión sin pedir el código. */
export function esEntradaConProveedor(ruta: string | undefined): boolean {
  return typeof ruta === "string" && /(^|\/)callback\//.test(ruta);
}

export const RUTAS_DE_ENTRADA: ReadonlySet<string> = new Set([RUTA_INGRESO, "/callback/:id", "/verify-email", ...RUTAS_CODIGO_SEGUNDA_CLAVE]);
const PREFIJO_RESTABLECIMIENTO = "reset-password:";
const SEGUNDOS_POR_MINUTO = 60;
const SEGUNDOS_POR_HORA = 3600;
const SEGUNDOS_POR_DIA = 86400;
const MS_POR_HORA = 3_600_000;

type Cuerpo = Record<string, unknown>;

// 14.13 y 06 RF-SEG-009.CA4: ningún token de Google se guarda (no hay token de refresco que cifrar).
const SIN_TOKENS_DE_PROVEEDOR = {
  accessToken: null,
  refreshToken: null,
  idToken: null,
  accessTokenExpiresAt: null,
  refreshTokenExpiresAt: null,
};

/** Lo que lleva el token para la API (06 RF-ARQ-005.CA1): `reauth_en` (D15) y, desde B10, `mfa` y `mfa_en` (RF-SEG-011.CA9). */
export type PayloadToken = {
  sid: string;
  emp: string | null;
  sa: boolean;
  reauth_en: number | null;
  mfa: boolean;
  mfa_en: number | null;
  jti: string;
};

const segundos = (fecha: Date | null) => (fecha ? Math.floor(fecha.getTime() / 1000) : null);

/** `reauth_en` es un NumericDate (segundos Unix enteros, RFC 7519, como `iat`) o `null`; `jti` es un UUID v4 (decisión 14.14). */
export function payloadDelToken(
  usuario: { role?: string | null },
  sesion: {
    id: string;
    activeOrganizationId?: string | null;
    reautenticado_en?: Date | null;
    segundo_factor_verificado_en?: Date | null;
  },
): PayloadToken {
  const reautenticado = sesion.reautenticado_en ? new Date(sesion.reautenticado_en) : null;
  const segundoFactor = sesion.segundo_factor_verificado_en ? new Date(sesion.segundo_factor_verificado_en) : null;
  return {
    sid: sesion.id,
    emp: sesion.activeOrganizationId ?? null,
    sa: usuario.role === "admin",
    reauth_en: segundos(reautenticado),
    mfa: segundoFactor !== null,
    mfa_en: segundos(segundoFactor),
    jti: randomUUID(),
  };
}

/**
 * El pool de `abasto_auth`. El esquema `better_auth` va por la conexión y no es un dato de contexto (decisión 14.20); node-postgres
 * solo usa sentencias preparadas con nombre cuando la consulta trae `name`, y el adaptador de Better Auth no lo pone (06 RF-ARQ-006.CA2).
 */
export function crearPoolAuth(config: ConfiguracionAuth): Pool {
  return new Pool({
    ...conexionConCa(config.bdWebUrl, process.env.BD_WEB_CA),
    options: "-c search_path=better_auth",
    application_name: "abasto-web",
    // `"rateLimit"."lastRequest"` es bigint y node-postgres lo entrega como texto; Better Auth 1.7.10 suma ese valor a la ventana al
    // calcular `Retry-After` y, con texto, concatena y devuelve un número de 15 cifras. Los bigint de `better_auth` caben en un número.
    types: { getTypeParser: (oid, formato) => (oid === TIPO_INT8 ? (valor: string) => Number(valor) : types.getTypeParser(oid, formato)) },
  });
}

/** Un error de verdad; la redirección con que terminan Google y la verificación del correo también es un `APIError` (302). */
export function esFalla(devuelto: unknown): boolean {
  return isAPIError(devuelto) && !(devuelto.statusCode >= 300 && devuelto.statusCode < 400);
}

/** Si la persona activó la segunda clave (`twoFactorEnabled` del plugin). */
export function conSegundaClave(usuario: unknown): boolean {
  return (usuario as { twoFactorEnabled?: unknown } | null)?.twoFactorEnabled === true;
}

/** La persona de una sesión con la segunda clave activa que todavía no escribió el código; `null` si no es el caso. */
export function sinCodigo(
  sesion: { user: { id: string; email: string }; session: unknown } | null,
): { id: string; correo: string } | null {
  if (!sesion || !conSegundaClave(sesion.user)) return null;
  const verificada = (sesion.session as { segundo_factor_verificado_en?: unknown } | null)?.segundo_factor_verificado_en;
  return verificada ? null : { id: sesion.user.id, correo: sesion.user.email };
}

/**
 * Cuarta vuelta (T34): la persona de cualquier sesión con la segunda clave activa, haya escrito o no el código. Con una sesión ya
 * verificada el plugin no cuenta los códigos errados (solo cuenta los del ingreso), y un acierto marca la reautenticación que
 * piden las acciones delicadas: sin esto, quien robara la cookie podía probar 3 códigos cada 10 s por IP sin límite real.
 */
export function conCodigoPropio(
  sesion: { user: { id: string; email: string }; session: unknown } | null,
): { id: string; correo: string } | null {
  if (!sesion || !conSegundaClave(sesion.user)) return null;
  return { id: sesion.user.id, correo: sesion.user.email };
}

function credencialesInvalidas(): APIError {
  return new APIError("UNAUTHORIZED", { code: "INVALID_EMAIL_OR_PASSWORD", message: "Invalid email or password" });
}

function contrasenaActualInvalida(): APIError {
  return new APIError("BAD_REQUEST", { code: "INVALID_PASSWORD", message: "Invalid password" });
}

function correoDelCuerpo(cuerpo: Cuerpo | undefined): string | null {
  return typeof cuerpo?.email === "string" && cuerpo.email.trim() !== "" ? cuerpo.email.trim().toLowerCase() : null;
}

/**
 * Avisa por correo que la cuenta quedó bloqueada (06 RF-SEG-013.CA3). Un fallo del envío no cambia la respuesta del ingreso: solo
 * queda el nombre del error en el registro, nunca la dirección ni el enlace.
 */
export async function avisarBloqueo(config: ConfiguracionAuth, dependencias: DependenciasAuth, correo: string): Promise<void> {
  try {
    if (!(await puedeEnviarCorreoCuenta(dependencias.pool, "correo-bloqueo", correo))) return;
    await dependencias.correo.enviar({
      plantilla: "bloqueo_por_intentos",
      destinatario: correo,
      datos: { enlace_recuperar: `${config.urlWeb}/recuperar-contrasena`, minutos: String(CLAVES_AUTH.login_bloqueo_minutos) },
    });
  } catch (error) {
    console.error(`auth: no se pudo enviar el aviso de bloqueo (${error instanceof Error ? error.name : "desconocido"})`);
  }
}

/** Avisa por correo que la contraseña cambió (01 RF-PLAT-006.CA3). Como el del bloqueo, un fallo del envío no cambia la respuesta. */
async function avisarContrasenaCambiada(config: ConfiguracionAuth, dependencias: DependenciasAuth, correo: string, nombre: string): Promise<void> {
  try {
    await dependencias.correo.enviar({
      plantilla: "contrasena_cambiada",
      destinatario: correo,
      datos: { nombre, enlace_recuperar: `${config.urlWeb}/recuperar-contrasena` },
    });
  } catch (error) {
    console.error(`auth: no se pudo enviar el aviso de contraseña cambiada (${error instanceof Error ? error.name : "desconocido"})`);
  }
}

function correoSinVerificar(): APIError {
  return new APIError("UNAUTHORIZED", { code: CODIGO_PROVEEDOR_SIN_VERIFICAR, message: "Provider email not verified" });
}

/**
 * Google y Microsoft solo con sus variables, sin token de refresco ni foto (14.13); una cuenta sin correo verificado por el proveedor
 * no entra ni crea nada (06 RF-SEG-013.CA2).
 */
export function proveedoresSociales(config: ConfiguracionAuth) {
  return {
    ...(config.google
      ? {
          google: {
            clientId: config.google.clientId,
            clientSecret: config.google.clientSecret,
            accessType: "online" as const,
            scope: ALCANCES_OAUTH,
            mapProfileToUser(perfil: { email_verified?: boolean }) {
              if (perfil.email_verified !== true) throw correoSinVerificar();
              return {};
            },
          },
        }
      : {}),
    ...(config.microsoft
      ? {
          microsoft: {
            clientId: config.microsoft.clientId,
            clientSecret: config.microsoft.clientSecret,
            tenantId: config.microsoft.tenantId,
            disableDefaultScope: true,
            scope: ALCANCES_OAUTH,
            disableProfilePhoto: true, // no se llama a Microsoft Graph
            mapProfileToUser(perfil: Record<string, unknown>) {
              if (!correoMicrosoftVerificado(perfil)) throw correoSinVerificar();
              // `emailVerified` se fija aquí: Better Auth lo calcula solo con `email_verified` y las listas, sin `xms_edov`.
              return { emailVerified: true };
            },
          },
        }
      : {}),
  } as const;
}

export function crearAuth(config: ConfiguracionAuth, dependencias: DependenciasAuth) {
  if (config.oauthSimulado && config.ambiente !== "local") throw new Error("El proveedor OAuth simulado solo vale en local");
  const simulados = configuracionGenericaSimulada(config);
  // Suma un intento fallido a una cuenta que existe y avisa por correo si con él queda bloqueada (14.8). Lo usan el ingreso, el cambio
  // de contraseña y la contraseña sobre el tope, que Better Auth rechaza antes de comparar y por eso no llega al gancho `after`.
  async function sumarIntentoFallido(authUserId: string, correo: string): Promise<void> {
    const intento = await registrarIntentoFallido(dependencias.pool, authUserId);
    if (intento.recienBloqueada) await avisarBloqueo(config, dependencias, correo);
  }
  // Lo mismo con una sesión ya abierta (contraseña actual o código errados), en su propio contador.
  async function sumarFalloDeSesion(authUserId: string, correo: string): Promise<void> {
    const intento = await registrarFalloDeSesion(dependencias.pool, authUserId);
    if (intento.recienBloqueada) await avisarBloqueo(config, dependencias, correo);
  }
  // Se asigna al final, con la instancia ya armada: pide el enlace para crear una contraseña (mismo correo que «Recuperar»).
  let pedirContrasena: (correo: string) => Promise<unknown> = async () => undefined;
  // Lo que se hashea para igualar el costo de una comparación real, sin hashear un cuerpo arbitrariamente largo.
  const paraHashear = (clave: unknown) => (typeof clave === "string" ? clave.slice(0, LARGO_MAX_CONTRASENA + 1) : "");
  const opcionesJwt: JwtOptions = {
    jwks: { keyPairConfig: { alg: "EdDSA", crv: "Ed25519" } },
    jwt: {
      issuer: config.urlWeb,
      audience: AUDIENCIA_API,
      expirationTime: `${CLAVES_AUTH.jwt_api_vigencia_minutos}m`,
      definePayload: ({ user, session }) => payloadDelToken(user as { role?: string | null }, session),
    },
    // 06 RF-ARQ-005.CA2: `get-session` no devuelve la cabecera `set-auth-jwt`; el token se pide con `auth.api.getToken` (decisión 14.1).
    disableSettingJwtHeader: true,
  };
  const instanciaNueva = betterAuth({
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
      // El enlace llegó a su correo: queda comprobado que es suyo, y la contraseña nueva levanta el bloqueo, como dice el aviso.
      async onPasswordReset({ user }) {
        await dependencias.pool.query('UPDATE "user" SET "emailVerified" = true WHERE id = $1 AND NOT "emailVerified"', [user.id]);
        await limpiarIntentos(dependencias.pool, user.id);
      },
      async sendResetPassword({ user, url }) {
        // 3 por hora por correo (decisión 14.6); al pasarse no se envía nada y la respuesta es la misma.
        if (!(await puedeEnviarCorreoCuenta(dependencias.pool, "correo-recuperacion", user.email))) return;
        guardarEnlaceLocal(user.email, url, "recuperacion");
        // Sin ningún modo de entrar es la cuenta que se confirmó desde otro navegador: su contraseña se borró al confirmar.
        const { rows } = await dependencias.pool.query('SELECT 1 FROM account WHERE "userId" = $1 LIMIT 1', [user.id]);
        await dependencias.correo.enviar({
          plantilla: rows.length > 0 ? "recuperacion" : "crea_tu_contrasena",
          destinatario: user.email,
          datos: { nombre: user.name, enlace: url, vigencia: `${CLAVES_AUTH.recuperacion_contrasena_vigencia_minutos} minutos` },
        });
      },
    },
    // 14.12: el identificador del enlace de restablecimiento se guarda como hash.
    verification: { storeIdentifier: "hashed" },
    emailVerification: {
      sendOnSignUp: true,
      autoSignInAfterVerification: true, // 14.21: verificar el correo abre la sesión
      expiresIn: CLAVES_AUTH.verificacion_correo_vigencia_horas * SEGUNDOS_POR_HORA,
      // Revisión del 16-12-2026: quien registra un correo ajeno no puede dejarle puesta su contraseña al dueño. Al confirmar, la
      // contraseña se conserva solo si el enlace se abre en el navegador que la eligió; si no, se borra (antes de dar el correo por
      // confirmado) y se manda el enlace para crear una. La sesión se abre igual: el dueño del correo ya está dentro.
      async beforeEmailVerification(usuario, peticion) {
        if (await claveElegidaAqui(dependencias.pool, config, usuario.id, peticion?.headers)) return;
        await dependencias.pool.query('DELETE FROM account WHERE "userId" = $1 AND "providerId" = \'credential\'', [usuario.id]);
      },
      async afterEmailVerification(usuario) {
        const { rows } = await dependencias.pool.query('SELECT 1 FROM account WHERE "userId" = $1', [usuario.id]);
        if (rows.length > 0) return;
        try {
          await pedirContrasena(usuario.email);
        } catch (error) {
          console.error(`auth: no se pudo pedir la contraseña nueva (${error instanceof Error ? error.name : "desconocido"})`);
        }
      },
      async sendVerificationEmail({ user, url }, request) {
        // El reenvío pedido por la persona cuenta por destinatario (decisión 14.6); la verificación que sale con el registro no cuenta.
        if (request && new URL(request.url).pathname.endsWith(RUTA_REENVIO_VERIFICACION)) {
          if (!(await puedeEnviarCorreoCuenta(dependencias.pool, "correo-cuenta", user.email))) return;
        }
        guardarEnlaceLocal(user.email, url);
        await dependencias.correo.enviar(correoDeVerificacion(user, url, CLAVES_AUTH.verificacion_correo_vigencia_horas));
      },
    },
    // TODO(definitiva): en local no hay tope, para registrar empresas de prueba seguidas.
    rateLimit: { enabled: config.limiteTasa ?? config.ambiente !== "local", storage: "database", customRules: REGLAS_TASA_BETTER_AUTH },
    // 06 RF-SEG-010.CA2: HttpOnly, SameSite=Lax, sin Domain; Secure y `__Secure-` solo con HTTPS (decisión 14.9).
    advanced: {
      useSecureCookies: cookiesSeguras(config.ambiente),
      defaultCookieAttributes: { httpOnly: true, sameSite: "lax" },
      crossSubDomainCookies: { enabled: false },
    },
    socialProviders: proveedoresSociales(config),
    // Vincular Google o Microsoft a una cuenta existente del mismo correo solo si el proveedor dice que el correo está verificado y
    // la cuenta local también lo está. `trustedProviders` queda vacío a propósito: un proveedor de confianza se vincularía aunque
    // no afirme el correo. El vínculo queda en auditoría (`usuario.proveedor_vinculado`, disparador sobre better_auth.account).
    account: {
      accountLinking: {
        enabled: true,
        trustedProviders: [],
        requireLocalEmailVerified: true,
        allowDifferentEmails: false,
        updateUserInfoOnLink: false,
      },
    },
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
          // El correo se compara siempre en minúsculas y sin espacios. Los términos se fijan solo al registrarse con correo
          // (14.15): con Google quedan pendientes (01 RF-PLAT-002.CA1). El disparador de la Tarea 5 los copia y audita.
          before: async (usuario, ctx) => {
            const datos: Cuerpo = { ...usuario, email: usuario.email.trim().toLowerCase() };
            if (ctx?.path === RUTA_REGISTRO) {
              datos.terminos_version = VERSION_LEGAL; // la que muestra el registro
              datos.terminos_aceptados_en = new Date();
            }
            return { data: datos };
          },
        },
      },
      session: {
        create: {
          // Revisión #12: la sesión que abre Google o Microsoft (`/callback/:id`) no pasó por el código. Con la segunda clave activa
          // nace sin reautenticar y sin `segundo_factor_verificado_en`: la web la manda a `/entrar/segunda-clave` y la API la frena.
          // D15: toda sesión nueva cuenta como reautenticada (acaba de escribir su contraseña o de volver con Google).
          // 14.11: la del super-admin dura `sesion_super_admin_vigencia_horas` desde que se crea.
          // Con la segunda clave activa, la sesión que abre el cambio de contraseña nace vencida: no pasó por el código, así que la
          // persona entra de nuevo con él. No depende de que después se pueda cerrar.
          before: async (sesion, ctx) => {
            const datos: Cuerpo = { ...sesion, reautenticado_en: new Date() };
            const { rows } = await dependencias.pool.query<{ role: string | null; twoFactorEnabled: boolean | null }>(
              'SELECT role, "twoFactorEnabled" FROM "user" WHERE id = $1',
              [sesion.userId],
            );
            if (rows[0]?.role === "admin") {
              datos.expiresAt = new Date(Date.now() + CLAVES_AUTH.sesion_super_admin_vigencia_horas * MS_POR_HORA);
            }
            if (esEntradaConProveedor(ctx?.path) && rows[0]?.twoFactorEnabled === true) {
              datos.reautenticado_en = null;
            }
            if (ctx?.path === RUTA_CAMBIO_CONTRASENA && rows[0]?.twoFactorEnabled === true) {
              datos.expiresAt = new Date(Date.now() - 1000);
              datos.reautenticado_en = null;
            }
            return { data: datos };
          },
        },
        update: {
          // 14.11: Better Auth renueva una sesión cuando `expiresAt - expiresIn + updateAge <= ahora`, y con 12 h eso pasa en la
          // primera lectura. A la del super-admin no se le cambia el vencimiento: se deja el que ya tiene.
          before: async (datos, ctx) => {
            if (datos.expiresAt === undefined) return;
            const actual = ctx?.context.session;
            if ((actual?.user as { role?: string | null } | undefined)?.role === "admin") {
              return { data: { expiresAt: actual?.session.expiresAt } };
            }
          },
        },
      },
      account: {
        create: { before: async () => ({ data: SIN_TOKENS_DE_PROVEEDOR }) },
        update: { before: async () => ({ data: SIN_TOKENS_DE_PROVEEDOR }) },
      },
    },
    hooks: {
      before: createAuthMiddleware(async (ctx) => {
        const cuerpo = ctx.body as Cuerpo | undefined;
        if (RUTAS_QUE_PIDEN_EL_CODIGO.has(ctx.path) || RUTAS_CODIGO_SEGUNDA_CLAVE.has(ctx.path)) {
          const sesion = await getSessionFromCtx(ctx);
          const pendiente = sinCodigo(sesion);
          if (pendiente && RUTAS_QUE_PIDEN_EL_CODIGO.has(ctx.path)) {
            throw new APIError("FORBIDDEN", { code: "SEGUNDO_FACTOR_REQUERIDO", message: "Primero escribe el código de tu segunda clave." });
          }
          // Revisión #1 y cuarta vuelta (T34): con una sesión abierta, haya escrito o no el código, el plugin no aplica su bloqueo;
          // aquí rige el de la cuenta (14.8). Bloqueada, un código no se compara (como la contraseña en la reautenticación).
          const persona = RUTAS_CODIGO_SEGUNDA_CLAVE.has(ctx.path) ? conCodigoPropio(sesion) : pendiente;
          if (persona && (await sesionBloqueada(dependencias.pool, persona.id))) {
            throw new APIError("UNAUTHORIZED", { code: "INVALID_CODE", message: "Invalid code" });
          }
        }
        if (ctx.path === RUTA_INGRESO) {
          const correo = correoDelCuerpo(cuerpo);
          // RF-SEG-013.CA4: una contraseña sobre el tope es una contraseña errada más. Better Auth la rechaza con PASSWORD_TOO_LONG antes
          // de buscar a la persona; aquí responde lo mismo que cualquier credencial errada, exista o no la cuenta y esté o no bloqueada.
          const larga = typeof cuerpo?.password === "string" && cuerpo.password.length > LARGO_MAX_CONTRASENA;
          if (correo === null) {
            if (larga) throw credencialesInvalidas();
            return;
          }
          const { rows } = await dependencias.pool.query<{ id: string }>('SELECT id FROM "user" WHERE email = $1', [correo]);
          const usuarioId = rows[0]?.id ?? null;
          // 14.8: una cuenta bloqueada responde igual que un correo inexistente, aunque la contraseña sea correcta.
          const bloqueada = usuarioId !== null && (await cuentaBloqueada(dependencias.pool, usuarioId));
          if (bloqueada || larga) {
            await ctx.context.password.hash(paraHashear(cuerpo?.password)); // mismo costo que un ingreso real
            if (larga && usuarioId !== null && !bloqueada) await sumarIntentoFallido(usuarioId, correo);
            throw credencialesInvalidas();
          }
          return { context: { body: { ...cuerpo, email: correo } } };
        }
        if (ctx.path === RUTA_CAMBIO_CONTRASENA) {
          const sesion = await getSessionFromCtx(ctx);
          if (!sesion || typeof cuerpo?.newPassword !== "string") return; // Better Auth responde 401 o 422
          // 14.8: verificar la contraseña actual es una reautenticación; una cuenta bloqueada no puede seguir adivinándola con una
          // sesión robada, y la respuesta no dice que está bloqueada.
          if (await sesionBloqueada(dependencias.pool, sesion.user.id)) {
            await ctx.context.password.hash(paraHashear(cuerpo.currentPassword));
            throw contrasenaActualInvalida();
          }
          if (typeof cuerpo.currentPassword === "string" && cuerpo.currentPassword.length > LARGO_MAX_CONTRASENA) {
            // Sobre el tope Better Auth responde PASSWORD_TOO_LONG sin comparar: aquí cuenta como contraseña actual errada.
            await ctx.context.password.hash(paraHashear(cuerpo.currentPassword));
            await sumarFalloDeSesion(sesion.user.id, sesion.user.email);
            throw contrasenaActualInvalida();
          }
          const problema = codigoProblemaDeContrasena(cuerpo.newPassword, sesion.user.email);
          if (problema !== null) throw new APIError("BAD_REQUEST", { code: problema, message: mensajeDelProblema(problema) });
          // 14.22: 06 RF-SEG-010.CA4 no deja elegir si se cierran las otras sesiones.
          return { context: { body: { ...cuerpo, revokeOtherSessions: true } } };
        }
        if (ctx.path === RUTA_ACTIVAR_SEGUNDA_CLAVE) {
          // 14.8: con la cuenta bloqueada, una sesión robada no sigue probando contraseñas por aquí (responde como una errada).
          const sesion = await getSessionFromCtx(ctx);
          if (sesion && (await sesionBloqueada(dependencias.pool, sesion.user.id))) {
            await ctx.context.password.hash(paraHashear(cuerpo?.password));
            throw new APIError("BAD_REQUEST", { code: "INVALID_PASSWORD", message: "Invalid password" });
          }
        }
        if (ctx.path === RUTA_RESTABLECER) {
          const clave = cuerpo?.token ?? ctx.query?.token;
          if (typeof clave !== "string" || typeof cuerpo?.newPassword !== "string") return;
          // 14.10: el correo de la cuenta sale del enlace (`verification.value` es el id del usuario).
          const verificacion = await ctx.context.internalAdapter.findVerificationValue(`${PREFIJO_RESTABLECIMIENTO}${clave}`);
          const usuario = verificacion ? await ctx.context.internalAdapter.findUserById(verificacion.value) : null;
          if (!usuario) return; // Better Auth responde INVALID_TOKEN
          const problema = codigoProblemaDeContrasena(cuerpo.newPassword, usuario.email);
          if (problema !== null) throw new APIError("BAD_REQUEST", { code: problema, message: mensajeDelProblema(problema) });
        }
      }),
      after: createAuthMiddleware(async (ctx) => {
        // Anota el navegador en el servidor, con las cabeceras de esta petición: el aviso de dispositivo nuevo no depende de la
        // pantalla de entrada (proto/correos).
        const anotar = async (sesion: NonNullable<typeof ctx.context.newSession>) => {
          try {
            const token = await getJwtToken({ ...ctx, context: { ...ctx.context, session: sesion } } as typeof ctx, opcionesJwt);
            await anotarDispositivo({ urlApi: config.urlApi }, token, ctx.headers ?? new Headers());
          } catch (error) {
            console.error(`auth: no se pudo anotar el dispositivo (${error instanceof Error ? error.name : "desconocido"})`);
          }
        };
        const recien = ctx.context.newSession;
        if (recien && esEntradaConProveedor(ctx.path) && !esFalla(ctx.context.returned) && conSegundaClave(recien.user)) {
          // Tercera vuelta: se anota antes de borrar la sesión, como el ingreso con contraseña. Así el dueño recibe el aviso de
          // dispositivo nuevo aunque quien entró con su cuenta de Google no tenga el código.
          await anotar(recien);
          // Revisión #1 (12-12-2026): la vuelta de Google o Microsoft no deja una sesión abierta a quien tiene segunda clave. Se hace
          // lo mismo que el plugin con `/sign-in/email`: se borra la sesión y se abre el desafío (cookie firmada `two_factor`), así
          // rigen los 5 intentos por desafío y el bloqueo de la cuenta. La persona sigue en /entrar/segunda-clave.
          deleteSessionCookie(ctx, true);
          await ctx.context.internalAdapter.deleteSession(recien.session.token);
          ctx.context.setNewSession(null);
          const identificador = `2fa-${generateRandomString(20)}`;
          const venceEn = new Date(Date.now() + SEGUNDOS_DESAFIO_SEGUNDA_CLAVE * 1000);
          await ctx.context.internalAdapter.createVerificationValue({ value: recien.user.id, identifier: identificador, expiresAt: venceEn });
          await ctx.context.internalAdapter.createVerificationValue({ value: "0", identifier: `2fa-attempts-${identificador}`, expiresAt: venceEn });
          const cookie = ctx.context.createAuthCookie(COOKIE_DESAFIO_SEGUNDA_CLAVE, { maxAge: SEGUNDOS_DESAFIO_SEGUNDA_CLAVE });
          await ctx.setSignedCookie(cookie.name, identificador, ctx.context.secret, cookie.attributes);
          throw ctx.redirect(`${config.urlWeb}${RUTA_CODIGO_AL_ENTRAR}`);
        }
        if (RUTAS_CODIGO_SEGUNDA_CLAVE.has(ctx.path) && esFalla(ctx.context.returned)) {
          // Revisión #1 y cuarta vuelta (T34): un código errado con cualquier sesión abierta suma al bloqueo de la cuenta (14.8).
          // Sin sesión (el desafío del ingreso) los cuenta el plugin.
          const devuelto = ctx.context.returned as APIError;
          const persona = devuelto.statusCode === 401 || devuelto.statusCode === 400 ? conCodigoPropio(await getSessionFromCtx(ctx)) : null;
          if (persona) await sumarFalloDeSesion(persona.id, persona.correo);
        }
        if (RUTAS_CODIGO_SEGUNDA_CLAVE.has(ctx.path)) {
          // B10 (06 RF-SEG-011.CA9 y RF-SEG-012): un código válido deja la marca en la sesión que lo verificó (al entrar, la nueva;
          // al activar, la que Better Auth crea; al reautenticar, la misma). Vale como segundo factor y como reautenticación.
          const devuelto = ctx.context.returned;
          if (isAPIError(devuelto) || typeof devuelto !== "object" || devuelto === null) return;
          const token = ctx.context.newSession?.session.token ?? (devuelto as { token?: unknown }).token;
          if (typeof token !== "string" || !token) return;
          await dependencias.pool.query(
            "UPDATE session SET segundo_factor_verificado_en = now(), reautenticado_en = now() WHERE token = $1",
            [token],
          );
        }
        // Toda sesión nueva (correo y contraseña, Google, verificar el correo) anota el navegador en el servidor, con las cabeceras
        // de esta petición: el aviso de dispositivo nuevo no depende de la pantalla de entrada (proto/correos).
        const nueva = ctx.context.newSession;
        // Con la segunda clave el ingreso devuelve `twoFactorRedirect` y esa sesión no sirve: se anota al verificar el código.
        const pideCodigo = (ctx.context.returned as { twoFactorRedirect?: unknown } | null)?.twoFactorRedirect === true;
        if (nueva && RUTAS_DE_ENTRADA.has(ctx.path) && !esFalla(ctx.context.returned) && !pideCodigo) await anotar(nueva);
        if (ctx.path !== RUTA_INGRESO && ctx.path !== RUTA_CAMBIO_CONTRASENA && ctx.path !== RUTA_ACTIVAR_SEGUNDA_CLAVE) return;
        const devuelto = ctx.context.returned;
        const esIngreso = ctx.path === RUTA_INGRESO;
        if (isAPIError(devuelto)) {
          // La contraseña errada suma en el ingreso, en el cambio de contraseña y al activar la segunda clave (14.8).
          const codigoErrado = esIngreso ? "INVALID_EMAIL_OR_PASSWORD" : "INVALID_PASSWORD";
          if ((devuelto.body as { code?: string } | undefined)?.code !== codigoErrado) return;
          let persona: { id: string; correo: string } | null = null;
          if (esIngreso) {
            const correo = correoDelCuerpo(ctx.body as Cuerpo | undefined);
            if (correo === null) return;
            // Un correo sin cuenta no crea filas (06 RF-SEG-013.CA3).
            const { rows } = await dependencias.pool.query<{ id: string }>('SELECT id FROM "user" WHERE email = $1', [correo]);
            if (rows[0]) persona = { id: rows[0].id, correo };
          } else {
            const sesion = await getSessionFromCtx(ctx);
            if (sesion) persona = { id: sesion.user.id, correo: sesion.user.email };
          }
          if (persona) await (esIngreso ? sumarIntentoFallido : sumarFalloDeSesion)(persona.id, persona.correo);
        } else if (ctx.path === RUTA_ACTIVAR_SEGUNDA_CLAVE && typeof devuelto === "object" && devuelto !== null) {
          // Cuarta vuelta (T44): la contraseña correcta al activar limpia los intentos, como en el cambio de contraseña. El plugin
          // responde sin `user`, así que la persona sale de la sesión.
          const sesion = await getSessionFromCtx(ctx);
          if (sesion) await limpiarIntentos(dependencias.pool, sesion.user.id);
        } else if (typeof devuelto === "object" && devuelto !== null && "user" in devuelto) {
          await limpiarIntentos(dependencias.pool, (devuelto as { user: { id: string } }).user.id);
          if (ctx.path === RUTA_CAMBIO_CONTRASENA) {
            const { email, name } = (devuelto as { user: { email: string; name: string } }).user;
            await avisarContrasenaCambiada(config, dependencias, email, name);
          }
        }
      }),
    },
    plugins: [
      organization({ allowUserToCreateOrganization: false, disableOrganizationDeletion: true }),
      admin({ adminRoles: ["admin"], defaultRole: "user" }),
      jwt(opcionesJwt),
      // B10: segunda clave TOTP (6 dígitos, 30 s) con 10 códigos de respaldo. Activarla pide la contraseña y un primer código
      // (no se salta la verificación). Sin «recordar este equipo»: cada ingreso pide el código. El secreto queda cifrado.
      twoFactor({
        issuer: "Abasto",
        skipVerificationOnEnable: false,
        totpOptions: { digits: 6, period: 30 },
        backupCodeOptions: { amount: 10, length: 10 },
      }),
      nextCookies(),
      // Solo local con ABASTO_OAUTH_SIMULADO=1 (oauth_simulado.ts); fuera de local la lista es vacía y el plugin no se agrega. El tipo
      // queda como tupla vacía para no tocar la inferencia de `auth.api` (el plugin no agrega rutas).
      ...((simulados.length > 0 ? [genericOAuth({ config: simulados })] : []) as []),
    ],
  });
  pedirContrasena = (correo) => instanciaNueva.api.requestPasswordReset({ body: { email: correo, redirectTo: "/restablecer" } });
  return instanciaNueva;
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
