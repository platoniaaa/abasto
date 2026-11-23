"use server";

// Acciones del servidor de las notificaciones push (proto/pwa). El navegador entrega la suscripción; la web la reenvía a la API con
// la sesión de la persona (la API fija persona y empresa desde la sesión, nunca desde lo que manda el navegador).
import { llamarApi } from "../../../lib/api";
import type { SuscripcionPush } from "../../../lib/pwa";

type Estado = { activas: number; esta: boolean | null };
export type Resultado = { ok: true; estado: Estado } | { ok: false; mensaje: string };

async function responder(r: Awaited<ReturnType<typeof llamarApi<Estado>>>): Promise<Resultado> {
  return r.ok ? { ok: true, estado: r.datos } : { ok: false, mensaje: r.error.mensaje };
}

export async function guardarSuscripcion(suscripcion: SuscripcionPush): Promise<Resultado> {
  return responder(await llamarApi<Estado>("/api/v1/usuarios/yo/push", { metodo: "POST", cuerpo: suscripcion }));
}

export async function quitarSuscripcion(endpoint: string): Promise<Resultado> {
  return responder(await llamarApi<Estado>("/api/v1/usuarios/yo/push/quitar", { metodo: "POST", cuerpo: { endpoint } }));
}

export async function consultarSuscripcion(endpoint: string): Promise<Resultado> {
  return responder(await llamarApi<Estado>("/api/v1/usuarios/yo/push/consultar", { metodo: "POST", cuerpo: { endpoint } }));
}
