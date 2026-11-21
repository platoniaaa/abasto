// Lo que la app instalable deja en el navegador y cómo se limpia (proto/pwa). Solo en el cliente.
import { CLAVE_ENDPOINT_LOCAL } from "../../lib/pwa";

function leerLocal(clave: string): string | null {
  try {
    return window.localStorage.getItem(clave);
  } catch {
    return null;
  }
}

function borrarLocal(clave: string): void {
  try {
    window.localStorage.removeItem(clave);
  } catch {
    // almacenamiento bloqueado: no hay nada que borrar
  }
}

/** Corta en `ms` lo que tarde: limpiar nunca puede trabar el cierre de sesión. */
function conPlazo<T>(promesa: Promise<T>, ms: number): Promise<T | undefined> {
  return Promise.race([promesa, new Promise<undefined>((r) => setTimeout(() => r(undefined), ms))]);
}

/**
 * Al cerrar sesión: el service worker borra sus cachés, el navegador se da de baja del push (y se avisa a la API si todavía hay
 * sesión) y se olvida la suscripción local. Así, en un teléfono compartido, la persona siguiente no recibe avisos de la anterior.
 */
export async function limpiarDispositivo(quitar?: (endpoint: string) => Promise<unknown>): Promise<void> {
  const trabajo = (async () => {
    if (!("serviceWorker" in navigator)) return;
    const registro = await navigator.serviceWorker.getRegistration();
    registro?.active?.postMessage({ tipo: "limpiar" });
    const suscripcion = await registro?.pushManager?.getSubscription();
    if (suscripcion) {
      if (quitar) await quitar(suscripcion.endpoint).catch(() => undefined);
      await suscripcion.unsubscribe().catch(() => false);
    }
    const local = leerLocal(CLAVE_ENDPOINT_LOCAL);
    if (local) {
      if (quitar) await quitar(local).catch(() => undefined);
      borrarLocal(CLAVE_ENDPOINT_LOCAL);
    }
  })().catch(() => undefined);
  await conPlazo(trabajo, 2500);
}

/**
 * Al entrar a la app (y al cambiar de empresa): si este navegador tiene una suscripción push que no es de esta persona en esta
 * empresa, se da de baja. Así el endpoint muere en el servicio de push y dejan de llegar los avisos de otra persona (un cierre de
 * sesión que no alcanzó a limpiar en un teléfono compartido) o de la empresa anterior; el trabajador borra esa fila al recibir 410.
 * Decisión: los avisos del teléfono son siempre de la persona y la empresa activas.
 */
export async function soltarSuscripcionAjena(consultar: (endpoint: string) => Promise<{ ok: boolean; esta?: boolean }>): Promise<void> {
  try {
    const local = leerLocal(CLAVE_ENDPOINT_LOCAL);
    if (local) {
      const r = await consultar(local);
      if (r.ok && r.esta === false) borrarLocal(CLAVE_ENDPOINT_LOCAL);
    }
    if (!("serviceWorker" in navigator)) return;
    const registro = await navigator.serviceWorker.getRegistration();
    const suscripcion = await registro?.pushManager?.getSubscription();
    if (!suscripcion) return;
    const r = await consultar(suscripcion.endpoint);
    if (r.ok && r.esta === false) await suscripcion.unsubscribe();
  } catch {
    // sin red: se revisa en la próxima visita
  }
}

export { borrarLocal, leerLocal };
