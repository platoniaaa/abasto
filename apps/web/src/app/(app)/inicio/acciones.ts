"use server";

import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import type { RespuestaRecepcion } from "../../../lib/recepcion";

/** «Llegó completo» o «No ha llegado» desde la tarjeta de Inicio (04 RF-COM-035), con la revisión que mostró la tarjeta.
 * «Llegó parcial» no pasa por aquí: las cantidades se escriben en el detalle de la OC. */
export async function responderRecepcion(orden: string, revision: number, respuesta: "completo" | "no_llego") {
  const r = await llamarApi<RespuestaRecepcion>(`/api/v1/ordenes/${orden}/pregunta-recepcion`, {
    metodo: "POST",
    cuerpo: { respuesta, canal: "panel" },
    revision,
    idempotencia: randomUUID(),
  });
  if (!r.ok) redirect(`/inicio?error=${encodeURIComponent(r.error.mensaje)}`);
  redirect(`/inicio?ok=${encodeURIComponent(r.datos.mensaje)}${r.datos.seguimiento_disponible ? "&seguimiento=1" : ""}`);
}
