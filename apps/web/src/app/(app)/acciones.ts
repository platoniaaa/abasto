"use server";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { llamarApi } from "../../lib/api";
import { copiarCookies, llamarAuth } from "../../lib/auth/manejador";

export async function salir() {
  const respuesta = await llamarAuth("/sign-out", { cuerpo: {}, cabeceras: new Headers(await headers()) });
  copiarCookies(respuesta, await cookies());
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

export async function armarOrdenes() {
  const r = await llamarApi("/api/v1/ordenes", { metodo: "POST" });
  if (!r.ok) redirect(`/sugerencias?error=${encodeURIComponent(r.error.mensaje)}`);
  redirect("/ordenes");
}

export async function ajustar(id: string, datos: FormData) {
  const r = await llamarApi(`/api/v1/sugerencias/${id}/ajuste`, {
    metodo: "POST",
    cuerpo: { cantidad: String(datos.get("cantidad")), motivo: String(datos.get("motivo")) },
  });
  if (!r.ok) redirect(`/sugerencias/${id}?error=${encodeURIComponent(r.error.campos?.[0]?.mensaje ?? r.error.mensaje)}`);
  redirect(`/sugerencias/${id}`);
}
