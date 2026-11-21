// Ayudas de la app instalable (proto/pwa) sin dependencias del navegador, para poder probarlas: cuándo invitar a instalar, cómo
// reconocer un iPhone y cómo armar la suscripción push que la API espera.

/** Días que la invitación a instalar no vuelve a aparecer después de cerrarla. */
export const DIAS_SIN_INVITAR = 30;
export const CLAVE_INVITACION_CERRADA = "abasto.instalar.cerrada";
const MS_POR_DIA = 86_400_000;

/** Si corresponde mostrar la invitación: nunca cerrada, o cerrada hace 30 días o más. Un valor ilegible cuenta como nunca. */
export function debeInvitar(cerradaEn: string | null, ahora: number = Date.now()): boolean {
  if (!cerradaEn) return true;
  const instante = Number(cerradaEn);
  if (!Number.isFinite(instante)) return true;
  return ahora - instante >= DIAS_SIN_INVITAR * MS_POR_DIA;
}

/** iPhone o iPad (también el iPad que se anuncia como Mac con pantalla táctil). Ahí no hay aviso nativo: se explican los pasos. */
export function esIos(agente: string, puntosTactiles = 0): boolean {
  if (/iPhone|iPad|iPod/i.test(agente)) return true;
  return /Macintosh/i.test(agente) && puntosTactiles > 1;
}

/** Ya abierta como app (desde el ícono): no se invita a instalar. */
export function enModoApp(standaloneMedia: boolean, navegadorStandalone: boolean | undefined): boolean {
  return standaloneMedia || navegadorStandalone === true;
}

/** La clave pública VAPID (base64url) como la pide `pushManager.subscribe`. */
export function claveDeServidor(base64url: string): Uint8Array<ArrayBuffer> {
  const relleno = "=".repeat((4 - (base64url.length % 4)) % 4);
  const binario = atob((base64url + relleno).replace(/-/g, "+").replace(/_/g, "/"));
  const salida = new Uint8Array(new ArrayBuffer(binario.length));
  for (let i = 0; i < binario.length; i++) salida[i] = binario.charCodeAt(i);
  return salida;
}

export type SuscripcionPush = { endpoint: string; claves: { p256dh: string; auth: string }; expira_en: string | null; navegador: string | null };

/** La suscripción del navegador (`PushSubscription.toJSON()`) en la forma de `POST /api/v1/usuarios/yo/push`. */
export function suscripcionParaApi(
  json: { endpoint?: string; expirationTime?: number | null; keys?: Record<string, string> },
  navegador: string | null,
): SuscripcionPush | null {
  if (!json.endpoint || !json.keys?.p256dh || !json.keys.auth) return null;
  return {
    endpoint: json.endpoint,
    claves: { p256dh: json.keys.p256dh, auth: json.keys.auth },
    expira_en: json.expirationTime ? new Date(json.expirationTime).toISOString() : null,
    navegador: navegador ? navegador.slice(0, 80) : null,
  };
}

/** Nombre legible y corto del navegador, sin la versión (no se guarda el user agent). */
export function navegadorLegible(agente: string): string {
  const nav = /Edg\//.test(agente) ? "Edge" : /Firefox\//.test(agente) ? "Firefox" : /Chrome\//.test(agente) ? "Chrome" : /Safari\//.test(agente) ? "Safari" : "Navegador";
  const so = /Android/.test(agente) ? "Android" : /iPhone|iPad/.test(agente) ? "iPhone" : /Windows/.test(agente) ? "Windows" : /Mac OS X/.test(agente) ? "Mac" : "";
  return so ? `${nav} en ${so}` : nav;
}

/**
 * Solo ambiente local: una suscripción sintética para no llamar al servicio de push del navegador (FCM, Mozilla, Apple), que es
 * externo. El trabajador la «envía» al registro de /dev/push. TODO(definitiva): fuera de local siempre la real del navegador; la
 * API rechaza este endpoint en los demás ambientes.
 */
export function suscripcionLocal(aleatorio: () => string = () => crypto.randomUUID()): SuscripcionPush {
  const p256dh = "B" + "A".repeat(86);
  return { endpoint: `https://push.invalid/local/${aleatorio()}`, claves: { p256dh, auth: "A".repeat(22) }, expira_en: null, navegador: "Simulado (local)" };
}

export const CLAVE_ENDPOINT_LOCAL = "abasto.push.endpoint_local";
