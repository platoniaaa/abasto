"use server";

import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import type { RespuestaRecepcion } from "../../../lib/recepcion";

/** «Llegó completo» o «No ha llegado» desde la tarjeta de Inicio (04 RF-COM-035), con la revisión que mostró la tarjeta.
 * «Llegó completo» lleva el día en que llegó (`llego_el`): la recepción queda con esa fecha y no con la del día en que alguien
 * respondió, así el plazo del proveedor no se infla. «Llegó parcial» no pasa por aquí: las cantidades se escriben en el detalle
 * de la OC. */
export async function responderRecepcion(orden: string, revision: number, respuesta: "completo" | "no_llego", datos?: FormData) {
  const cuerpo: Record<string, unknown> = { respuesta, canal: "panel" };
  const llegoEl = respuesta === "completo" ? String(datos?.get("llego_el") ?? "").trim() : "";
  if (llegoEl) cuerpo.fecha_recepcion = llegoEl;
  const r = await llamarApi<RespuestaRecepcion>(`/api/v1/ordenes/${orden}/pregunta-recepcion`, {
    metodo: "POST",
    cuerpo,
    revision,
    idempotencia: randomUUID(),
  });
  if (!r.ok) redirect(`/inicio?error=${encodeURIComponent(r.error.mensaje)}`);
  redirect(`/inicio?ok=${encodeURIComponent(r.datos.mensaje)}${r.datos.seguimiento_disponible ? "&seguimiento=1" : ""}`);
}
