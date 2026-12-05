"use server";

// Las acciones de «Pedidos». La API vuelve a comprobar el permiso (el Encargado pide; el Comprador y el Administrador crean
// calzadas y resuelven), la sucursal y la revisión. Si algo falla, el formulario vuelve con lo escrito y una clave nueva.
import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { type EstadoFormulario, TEXTOS, cuerpoCalzada, cuerpoPedido, textoDeError, valoresDe } from "./textos";

const RUTA = "/pedidos";

function volver(pestana: string, r: { ok: true } | { ok: false; error: { mensaje: string; campos?: { mensaje: string }[] } }, ok: string): never {
  const consulta = new URLSearchParams({ pestana });
  consulta.set(r.ok ? "ok" : "error", r.ok ? ok : textoDeError(r.error));
  redirect(`${RUTA}?${consulta.toString()}`);
}

export async function crearCalzada(_anterior: EstadoFormulario, datos: FormData): Promise<EstadoFormulario> {
  const clave = String(datos.get("clave") ?? "") || randomUUID();
  const r = await llamarApi<{ aviso: string | null }>("/api/v1/compras-calzadas", { metodo: "POST", cuerpo: cuerpoCalzada(datos), idempotencia: clave });
  if (!r.ok) return { error: textoDeError(r.error), valores: valoresDe(datos), clave: randomUUID() };
  volver("calzadas", r, r.datos.aviso ?? "Listo, quedó en el borrador de la orden de su proveedor.");
}

export async function pedirProducto(_anterior: EstadoFormulario, datos: FormData): Promise<EstadoFormulario> {
  const clave = String(datos.get("clave") ?? "") || randomUUID();
  const r = await llamarApi("/api/v1/solicitudes-sucursal", { metodo: "POST", cuerpo: cuerpoPedido(datos), idempotencia: clave });
  if (!r.ok) return { error: textoDeError(r.error), valores: valoresDe(datos), clave: randomUUID() };
  volver("sucursal", r, TEXTOS.pedidoEnviado);
}

export async function cambiarCalzada(id: string, revision: number, accion: "agregar-a-orden" | "entregada" | "anular") {
  const ok = { "agregar-a-orden": "Listo, la agregué a la orden.", entregada: "Listo, quedó entregada.", anular: "Anulaste la compra." }[accion];
  volver("calzadas", await llamarApi(`/api/v1/compras-calzadas/${id}/${accion}`, { metodo: "POST", revision }), ok);
}

export async function resolverPedido(id: string, revision: number, decision: "aceptar" | "rechazar", datos: FormData) {
  const respuesta = String(datos.get("respuesta") ?? "").trim();
  const cuerpo = decision === "rechazar" ? { decision, respuesta } : { decision };
  const ok = decision === "aceptar" ? "Aceptaste el pedido. Le avisamos a la sucursal." : "Rechazaste el pedido. Le contamos a la sucursal por qué.";
  volver("sucursal", await llamarApi(`/api/v1/solicitudes-sucursal/${id}/resolver`, { metodo: "POST", cuerpo, revision }), ok);
}
