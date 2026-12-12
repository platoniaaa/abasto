"use server";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { dejarAviso } from "../../../lib/aviso_pagina";

export type ResultadoCalculo = { ok: true } | { ok: false; mensaje: string };

/**
 * Calcula con lo cargado y devuelve el resultado en vez de redirigir (la pantalla de cargas lo llama sola cuando ya están las
 * cuatro planillas, y la carga del ejemplo al terminar). Usa el nivel de servicio que la persona eligió en la configuración
 * inicial, igual que `calcular` de `(app)/acciones.ts`; sin respuesta rige el 95%.
 */
export async function calcularAhora(): Promise<ResultadoCalculo> {
  const arranque = await llamarApi<{ respuestas: Record<string, { nivel_servicio?: string }> }>("/api/v1/onboarding");
  const nivel = Number((arranque.ok && arranque.datos.respuestas.OB15?.nivel_servicio) || 0.95);
  const r = await llamarApi("/api/v1/calculos", { metodo: "POST", cuerpo: { nivel_servicio: nivel, dias_recientes: 90, dias_cobertura: 14 } });
  return r.ok ? { ok: true } : { ok: false, mensaje: r.error.mensaje };
}

const RUTA_DATOS = "/datos";
const ID_DE_CARGA = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * Descarta una carga de la lista «Archivos sin terminar» (revisión 12-12-2026 #13): una carga revisada y dejada a medias ocupaba
 * el espacio de la empresa sin forma de soltarla. La API borra su archivo; el aviso queda en la cookie de la página, no en la URL.
 */
export async function descartarCarga(datos: FormData): Promise<void> {
  const id = String(datos.get("id") ?? "");
  const nombre = String(datos.get("nombre") ?? "").slice(0, 120);
  if (!ID_DE_CARGA.test(id)) {
    await dejarAviso(RUTA_DATOS, { error: "No encontramos ese archivo. Recarga la página." });
    redirect(RUTA_DATOS);
  }
  const r = await llamarApi(`/api/v1/cargas/previas/${id}/descartar`, { metodo: "POST" });
  await dejarAviso(RUTA_DATOS, r.ok ? { ok: `Descarté «${nombre}»: ya no ocupa espacio.` } : { error: r.error.mensaje });
  redirect(RUTA_DATOS);
}
