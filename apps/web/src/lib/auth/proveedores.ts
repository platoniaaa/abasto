// Proveedores para entrar o crear la cuenta sin contraseña: Google y Microsoft (decisión del fundador del 20-11-2026). Cada uno se
// enciende solo con sus variables; en `local` puede ir simulado (ABASTO_OAUTH_SIMULADO=1) para probar sin cuentas reales.
import type { ConfiguracionAuth } from "./configuracion_auth";

export const PROVEEDORES = ["google", "microsoft"] as const;
export type Proveedor = (typeof PROVEEDORES)[number];

export const NOMBRE_PROVEEDOR: Record<Proveedor, string> = { google: "Google", microsoft: "Microsoft" };

/** Solo `openid email profile`: nada de tokens de refresco ni permisos sobre el correo o los archivos de la persona. */
export const ALCANCES_OAUTH = ["openid", "email", "profile"];

export function esProveedor(valor: string): valor is Proveedor {
  return (PROVEEDORES as readonly string[]).includes(valor);
}

/** Los proveedores con cliente real configurado. */
export function proveedoresReales(config: ConfiguracionAuth): Proveedor[] {
  return PROVEEDORES.filter((p) => (p === "google" ? config.google : config.microsoft) != null);
}

/** Los que van simulados: solo en `local`, con la marca, y solo los que no tienen cliente real. */
export function proveedoresSimulados(config: ConfiguracionAuth): Proveedor[] {
  if (config.ambiente !== "local" || config.oauthSimulado !== true) return [];
  const reales = proveedoresReales(config);
  return PROVEEDORES.filter((p) => !reales.includes(p));
}

/** Los botones que se muestran y las rutas de Better Auth que se abren. Sin claves (ni simulado), ninguno. */
export function proveedoresActivos(config: ConfiguracionAuth): Proveedor[] {
  const activos = new Set([...proveedoresReales(config), ...proveedoresSimulados(config)]);
  return PROVEEDORES.filter((p) => activos.has(p));
}

/**
 * Microsoft no siempre afirma que el correo es de la persona: vale `email_verified`, que el correo esté en `verified_primary_email` o
 * `verified_secondary_email`, o `xms_edov` (el dominio del correo es del inquilino). Sin eso, no entra.
 */
export function correoMicrosoftVerificado(perfil: Record<string, unknown>): boolean {
  const correo = typeof perfil.email === "string" ? perfil.email.toLowerCase() : "";
  if (!correo) return false;
  if (perfil.email_verified === true) return true;
  if (perfil.xms_edov === true || perfil.xms_edov === "1" || perfil.xms_edov === 1) return true;
  const lista = (v: unknown) => (Array.isArray(v) ? v : typeof v === "string" ? [v] : []).map((x) => String(x).toLowerCase());
  return lista(perfil.verified_primary_email).includes(correo) || lista(perfil.verified_secondary_email).includes(correo);
}

/** «Google», «Google o Microsoft»: los proveedores activos en palabras, para los textos que los nombran. Sin ninguno, vacío. */
export function nombresProveedores(activos: readonly Proveedor[]): string {
  const nombres = activos.map((p) => NOMBRE_PROVEEDOR[p]);
  return nombres.length <= 1 ? (nombres[0] ?? "") : `${nombres.slice(0, -1).join(", ")} o ${nombres.at(-1)}`;
}
