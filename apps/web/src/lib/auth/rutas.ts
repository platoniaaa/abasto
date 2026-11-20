// Lista cerrada de rutas de Better Auth que la web deja pasar (06 RF-SEG-033.CA1, ajustada por C3 y por la decisión 14.1 del plan B1).
// Toda otra ruta responde 404 sin llegar a Better Auth. Las de `two-factor` (B10) son solo las que usan las pantallas de la segunda
// clave: activar (con contraseña), verificar el código o un código de respaldo y regenerar los códigos; `/token` y `/verify-password` solo se usan
// desde el servidor por `auth.api` (RF-ARQ-005.CA2, D15).

export type RutaPermitida = { metodo: "GET" | "POST"; ruta: string; nombre: string; soloConGoogle: boolean };

export const RUTAS_PERMITIDAS: readonly RutaPermitida[] = [
  { metodo: "POST", ruta: "/sign-up/email", nombre: "signUpEmail", soloConGoogle: false },
  { metodo: "POST", ruta: "/sign-in/email", nombre: "signInEmail", soloConGoogle: false },
  { metodo: "POST", ruta: "/sign-in/social", nombre: "signInSocial", soloConGoogle: true },
  { metodo: "GET", ruta: "/callback/google", nombre: "callbackOAuth", soloConGoogle: true },
  { metodo: "POST", ruta: "/sign-out", nombre: "signOut", soloConGoogle: false },
  { metodo: "GET", ruta: "/get-session", nombre: "getSession", soloConGoogle: false },
  { metodo: "GET", ruta: "/verify-email", nombre: "verifyEmail", soloConGoogle: false },
  { metodo: "POST", ruta: "/send-verification-email", nombre: "sendVerificationEmail", soloConGoogle: false },
  { metodo: "POST", ruta: "/request-password-reset", nombre: "requestPasswordReset", soloConGoogle: false },
  { metodo: "GET", ruta: "/reset-password/:token", nombre: "requestPasswordResetCallback", soloConGoogle: false },
  { metodo: "POST", ruta: "/reset-password", nombre: "resetPassword", soloConGoogle: false },
  { metodo: "POST", ruta: "/change-password", nombre: "changePassword", soloConGoogle: false },
  { metodo: "POST", ruta: "/organization/set-active", nombre: "setActiveOrganization", soloConGoogle: false },
  { metodo: "GET", ruta: "/list-sessions", nombre: "listSessions", soloConGoogle: false },
  { metodo: "POST", ruta: "/revoke-session", nombre: "revokeSession", soloConGoogle: false },
  { metodo: "POST", ruta: "/revoke-other-sessions", nombre: "revokeOtherSessions", soloConGoogle: false },
  { metodo: "POST", ruta: "/revoke-sessions", nombre: "revokeSessions", soloConGoogle: false },
  { metodo: "GET", ruta: "/jwks", nombre: "getJwks", soloConGoogle: false },
  { metodo: "POST", ruta: "/two-factor/enable", nombre: "enableTwoFactor", soloConGoogle: false },
  { metodo: "POST", ruta: "/two-factor/verify-totp", nombre: "verifyTOTP", soloConGoogle: false },
  { metodo: "POST", ruta: "/two-factor/verify-backup-code", nombre: "verifyBackupCode", soloConGoogle: false },
  { metodo: "POST", ruta: "/two-factor/generate-backup-codes", nombre: "generateBackupCodes", soloConGoogle: false },
];

/** Rutas que Better Auth tiene y la web no expone por HTTP: solo `auth.api` desde el servidor (decisión 14.1). */
export const RUTAS_SOLO_SERVIDOR = ["/token", "/verify-password"] as const;

const MARCA_TOKEN = ":token";
const SEGMENTO_DE_TOKEN = /^[A-Za-z0-9._-]+$/;

function coincide(patron: string, ruta: string): boolean {
  if (!patron.endsWith(MARCA_TOKEN)) return patron === ruta;
  const prefijo = patron.slice(0, -MARCA_TOKEN.length);
  return ruta.startsWith(prefijo) && SEGMENTO_DE_TOKEN.test(ruta.slice(prefijo.length));
}

/** Comparación exacta: nada de mayúsculas distintas, barras finales, barras dobles ni segmentos vacíos. */
export function rutaPermitida(metodo: string, ruta: string, opciones: { google: boolean }): RutaPermitida | null {
  for (const permitida of RUTAS_PERMITIDAS) {
    if (permitida.soloConGoogle && !opciones.google) continue;
    if (permitida.metodo === metodo && coincide(permitida.ruta, ruta)) return permitida;
  }
  return null;
}
