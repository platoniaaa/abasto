"use server";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { llamarApi } from "../../lib/api";
import { copiarCookies, llamarAuth } from "../../lib/auth/manejador";
import { dejarAviso } from "../../lib/aviso_pagina";
import { COOKIE_INVITACION } from "../../lib/invitacion";
import { COOKIE_PLAN_INTERES } from "../../lib/planes";
import { COOKIE_REBOTES_VISTOS } from "../../lib/rebotes";

export async function salir() {
  const respuesta = await llamarAuth("/sign-out", { cuerpo: {}, cabeceras: new Headers(await headers()) });
  const galletas = await cookies();
  copiarCookies(respuesta, galletas);
  // Lo que eligió o abrió quien sale no es de quien entre después en este navegador.
  galletas.delete(COOKIE_INVITACION);
  galletas.delete(COOKIE_PLAN_INTERES);
  redirect("/entrar");
}

/** Calcula con el nivel de servicio que la persona eligió en el arranque; sin respuesta rige el 95%. */
export async function calcular(destino: string) {
  const arranque = await llamarApi<{ respuestas: Record<string, { nivel_servicio?: string }> }>("/api/v1/onboarding");
  const nivel = Number((arranque.ok && arranque.datos.respuestas.OB15?.nivel_servicio) || 0.95);
  const r = await llamarApi("/api/v1/calculos", { metodo: "POST", cuerpo: { nivel_servicio: nivel, dias_recientes: 90, dias_cobertura: 14 } });
  if (!r.ok) redirect(`${destino}?error=${encodeURIComponent(r.error.mensaje)}`);
  redirect(destino);
}

type OrdenesArmadas = { ordenes: string[]; pendientes_provisional?: string[]; ya_en_otra_orden?: number[] };

/** «{n} productos ya estaban en otra OC y no se agregaron.» (04 RF-COM-001.CA3), con el número de esas OC. `numeros` trae uno
 * por producto, como `ya_en_otra_orden` de la API. */
function textoYaEnOtraOrden(numeros: number[]): string {
  const lista = [...new Set(numeros)].sort((a, b) => a - b).map((n) => `N° ${n}`).join(", ");
  return numeros.length === 1
    ? `1 producto ya estaba en otra OC (${lista}) y no se agregó.`
    : `${numeros.length} productos ya estaban en otra OC (${lista}) y no se agregaron.`;
}

/** Arma los borradores de OC: con todo lo sugerido o, si el formulario trae `sugerencia`, solo con las elegidas (04 RF-COM-001). */
export async function armarOrdenes(datos?: FormData) {
  const elegidas = datos?.getAll("sugerencia").map(String) ?? [];
  // Las referenciales solo entran si la persona marcó «Entiendo que es provisional» (confianza T1).
  const provisionales = datos?.getAll("provisional").map(String) ?? [];
  const cuerpo = elegidas.length > 0 ? { sugerencia_ids: elegidas, provisionales_entendidas: provisionales } : undefined;
  const r = await llamarApi<OrdenesArmadas>("/api/v1/ordenes", { metodo: "POST", cuerpo });
  if (!r.ok) redirect(`/sugerencias?error=${encodeURIComponent(r.error.mensaje)}`);
  // Lo que ya está en otra OC no se pide dos veces, y la persona lo sabe aunque se arme el resto o no quede nada que armar.
  const yaEnOtra = r.datos.ya_en_otra_orden ?? [];
  const avisoYaEnOtra = yaEnOtra.length > 0 ? textoYaEnOtraOrden(yaEnOtra) : null;
  if (r.datos.ordenes.length === 0) {
    const avisos = [avisoYaEnOtra];
    if ((r.datos.pendientes_provisional?.length ?? 0) > 0) {
      avisos.push("Los productos con números provisionales no entran solos: márcalos con «Entiendo que es provisional» y elígelos.");
    }
    const texto = avisos.filter(Boolean).join(" ");
    if (texto) redirect(`/sugerencias?error=${encodeURIComponent(texto)}`);
  }
  const destino = r.datos.ordenes.length === 1 ? `/ordenes/${r.datos.ordenes[0]}` : "/ordenes";
  if (avisoYaEnOtra) await dejarAviso(destino, { ok: avisoYaEnOtra });
  redirect(destino);
}

export async function ajustar(id: string, datos: FormData) {
  const r = await llamarApi(`/api/v1/sugerencias/${id}/ajuste`, {
    metodo: "POST",
    // El motivo es opcional (bloque 4): sin motivo no se manda.
    cuerpo: { cantidad: String(datos.get("cantidad")), motivo: String(datos.get("motivo") ?? "").trim() || null },
  });
  if (!r.ok) redirect(`/sugerencias/${id}?error=${encodeURIComponent(r.error.campos?.[0]?.mensaje ?? r.error.mensaje)}`);
  redirect(`/sugerencias/${id}`);
}

/** «Sí, es de temporada» o «Ya no es de temporada» (bandera ESTACIONAL_CANDIDATO del motor); se nota en el próximo cálculo. */
export async function marcarTemporada(producto: string, revision: number, valor: boolean, destino: string) {
  const r = await llamarApi(`/api/v1/productos/${producto}`, { metodo: "PATCH", cuerpo: { es_estacional_declarado: valor }, revision });
  if (!r.ok) redirect(`${destino}?error=${encodeURIComponent(r.error.mensaje)}`);
  const ok = valor ? "Listo: lo marqué como de temporada. Se nota en el próximo cálculo." : "Listo: ya no es de temporada. Se nota en el próximo cálculo.";
  redirect(`${destino}?ok=${encodeURIComponent(ok)}`);
}

/** «Entendido» en la franja de correos rebotados: los oculta en este navegador hasta que rebote otro (no cambia datos). */
export async function ocultarRebotes(datos: FormData) {
  const hasta = String(datos.get("hasta") ?? "");
  if (!Number.isNaN(Date.parse(hasta))) {
    (await cookies()).set(COOKIE_REBOTES_VISTOS, hasta, { httpOnly: true, sameSite: "lax", path: "/", maxAge: 60 * 60 * 24 * 30 });
  }
  // Vuelve a la pantalla donde estaba (solo la ruta propia; nunca otro sitio).
  let destino = "/inicio";
  try {
    const desde = new URL((await headers()).get("referer") ?? "");
    if (desde.pathname.startsWith("/") && !desde.pathname.startsWith("//")) destino = desde.pathname;
  } catch {
    // sin referer válido: al inicio
  }
  redirect(destino);
}

/** Los meses y las fechas especiales en que un producto de todo el año vende más y, si se sabe, cuántas veces más. */
export async function guardarMesesFuertes(producto: string, revision: number, destino: string, datos: FormData) {
  const meses = datos.getAll("mes").map(Number);
  const fechas = datos.getAll("fecha").map(String);
  const algo = meses.length + fechas.length > 0;
  const factor = String(datos.get("factor") ?? "").trim();
  const cuerpo = { meses_alta: meses, fechas_alta: fechas, factor_alta_declarado: algo && factor ? factor : null }; // la API lo lee a la chilena
  const r = await llamarApi(`/api/v1/productos/${producto}`, { metodo: "PATCH", cuerpo, revision });
  if (!r.ok) redirect(`${destino}?error=${encodeURIComponent(r.error.campos?.[0]?.mensaje ?? r.error.mensaje)}`);
  const ok = algo ? "Listo: guardé los meses fuertes. Se nota en el próximo cálculo." : "Listo: quité los meses fuertes. Se nota en el próximo cálculo.";
  redirect(`${destino}?ok=${encodeURIComponent(ok)}`);
}
