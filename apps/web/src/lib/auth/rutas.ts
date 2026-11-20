// Lista cerrada de rutas de Better Auth que la web deja pasar (06 RF-SEG-033.CA1, ajustada por C3 y por la decisión 14.1 del plan B1).
// Toda otra ruta responde 404 sin llegar a Better Auth. Sin rutas de `two-factor` (B10); `/token` y `/verify-password` solo se usan
// desde el servidor por `auth.api` (RF-ARQ-005.CA2, D15). Las de Google y Microsoft solo existen con ese proveedor activo.
import type { Proveedor } from "./proveedores";

export type RutaPermitida = {
  metodo: "GET" | "POST";
  ruta: string;
  nombre: string;
  /** `"alguno"`: con cualquier proveedor activo; un proveedor: solo con ese; `null`: siempre. */
  proveedor: Proveedor | "alguno" | null;
};

export const RUTAS_PERMITIDAS: readonly RutaPermitida[] = [
  { metodo: "POST", ruta: "/sign-up/email", nombre: "signUpEmail", proveedor: null },
  { metodo: "POST", ruta: "/sign-in/email", nombre: "signInEmail", proveedor: null },
  { metodo: "POST", ruta: "/sign-in/social", nombre: "signInSocial", proveedor: "alguno" },
  { metodo: "GET", ruta: "/callback/google", nombre: "callbackOAuth", proveedor: "google" },
  { metodo: "GET", ruta: "/callback/microsoft", nombre: "callbackOAuth", proveedor: "microsoft" },
  { metodo: "POST", ruta: "/sign-out", nombre: "signOut", proveedor: null },
  { metodo: "GET", ruta: "/get-session", nombre: "getSession", proveedor: null },
  { metodo: "GET", ruta: "/verify-email", nombre: "verifyEmail", proveedor: null },
  { metodo: "POST", ruta: "/send-verification-email", nombre: "sendVerificationEmail", proveedor: null },
  { metodo: "POST", ruta: "/request-password-reset", nombre: "requestPasswordReset", proveedor: null },
  { metodo: "GET", ruta: "/reset-password/:token", nombre: "requestPasswordResetCallback", proveedor: null },
  { metodo: "POST", ruta: "/reset-password", nombre: "resetPassword", proveedor: null },
  { metodo: "POST", ruta: "/change-password", nombre: "changePassword", proveedor: null },
  { metodo: "POST", ruta: "/organization/set-active", nombre: "setActiveOrganization", proveedor: null },
  { metodo: "GET", ruta: "/list-sessions", nombre: "listSessions", proveedor: null },
  { metodo: "POST", ruta: "/revoke-session", nombre: "revokeSession", proveedor: null },
  { metodo: "POST", ruta: "/revoke-other-sessions", nombre: "revokeOtherSessions", proveedor: null },
  { metodo: "POST", ruta: "/revoke-sessions", nombre: "revokeSessions", proveedor: null },
  { metodo: "GET", ruta: "/jwks", nombre: "getJwks", proveedor: null },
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

function abierta(permitida: RutaPermitida, proveedores: readonly Proveedor[]): boolean {
  if (permitida.proveedor === null) return true;
  if (permitida.proveedor === "alguno") return proveedores.length > 0;
  return proveedores.includes(permitida.proveedor);
}

/** Comparación exacta: nada de mayúsculas distintas, barras finales, barras dobles ni segmentos vacíos. */
export function rutaPermitida(metodo: string, ruta: string, opciones: { proveedores: readonly Proveedor[] }): RutaPermitida | null {
  for (const permitida of RUTAS_PERMITIDAS) {
    if (!abierta(permitida, opciones.proveedores)) continue;
    if (permitida.metodo === metodo && coincide(permitida.ruta, ruta)) return permitida;
  }
  return null;
}
