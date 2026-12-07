"use server";

// Las acciones de «Pedidos». La API vuelve a comprobar el permiso (el Encargado pide; el Comprador y el Administrador crean
// calzadas y resuelven), la sucursal y la revisión. Si algo falla, el formulario vuelve con lo escrito y una clave nueva.
import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { dejarAviso } from "../../../lib/aviso_pagina";
import { type EstadoFormulario, TEXTOS, cuerpoCalzada, cuerpoPedido, textoDeError, valoresDe } from "./textos";

const RUTA = "/pedidos";

async function volver(
  pestana: string,
  r: { ok: true } | { ok: false; error: { mensaje: string; campos?: { mensaje: string }[] } },
  ok: string,
): Promise<never> {
  await dejarAviso(RUTA, r.ok ? { ok } : { error: textoDeError(r.error) });
  redirect(`${RUTA}?${new URLSearchParams({ pestana }).toString()}`);
}

export async function crearCalzada(_anterior: EstadoFormulario, datos: FormData): Promise<EstadoFormulario> {
  const clave = String(datos.get("clave") ?? "") || randomUUID();
  const r = await llamarApi<{ aviso: string | null }>("/api/v1/compras-calzadas", { metodo: "POST", cuerpo: cuerpoCalzada(datos), idempotencia: clave });
  if (!r.ok) return { error: textoDeError(r.error), valores: valoresDe(datos), clave: randomUUID() };
  return volver("calzadas", r, r.datos.aviso ?? "Listo, quedó en el borrador de la orden de su proveedor.");
}

export async function pedirProducto(_anterior: EstadoFormulario, datos: FormData): Promise<EstadoFormulario> {
  const clave = String(datos.get("clave") ?? "") || randomUUID();
  const r = await llamarApi("/api/v1/solicitudes-sucursal", { metodo: "POST", cuerpo: cuerpoPedido(datos), idempotencia: clave });
  if (!r.ok) return { error: textoDeError(r.error), valores: valoresDe(datos), clave: randomUUID() };
  return volver("sucursal", r, TEXTOS.pedidoEnviado);
}

export async function cambiarCalzada(id: string, revision: number, accion: "agregar-a-orden" | "entregada" | "anular", datos?: FormData) {
  const ok = { "agregar-a-orden": "Listo, la agregué a la orden.", entregada: "Listo, quedó entregada.", anular: "Anulaste la compra." }[accion];
  // «Marcar entregada» manda el día en que el cliente se la llevó: Abasto separa esa venta de la demanda normal.
  const fechaEntrega = accion === "entregada" ? String(datos?.get("fecha_entrega") ?? "").trim() : "";
  const cuerpo = fechaEntrega ? { fecha_entrega: fechaEntrega } : undefined;
  return volver("calzadas", await llamarApi(`/api/v1/compras-calzadas/${id}/${accion}`, { metodo: "POST", revision, cuerpo }), ok);
}

/** Busca en todo el catálogo (no solo en los primeros productos) para los formularios de Pedidos. */
export async function buscarProductos(q: string): Promise<{ id: string; texto: string }[]> {
  const texto = q.trim();
  const r = await llamarApi<{ datos: { id: string; codigo: string; descripcion: string | null }[] }>(
    `/api/v1/productos?${new URLSearchParams({ ...(texto ? { q: texto } : {}), limite: "50" }).toString()}`,
  );
  return r.ok ? r.datos.datos.map((p) => ({ id: p.id, texto: p.descripcion ? `${p.codigo} · ${p.descripcion}` : p.codigo })) : [];
}

export async function resolverPedido(id: string, revision: number, decision: "aceptar" | "rechazar", datos: FormData) {
  const respuesta = String(datos.get("respuesta") ?? "").trim();
  // Aceptar puede ajustar la cantidad; vacía o igual, queda la que dice la línea de la orden.
  const cantidad = String(datos.get("cantidad") ?? "").trim();
  const cuerpo = decision === "rechazar" ? { decision, respuesta } : { decision, ...(cantidad ? { cantidad } : {}) };
  const ok = decision === "aceptar" ? "Aceptaste el pedido. Le avisamos a la sucursal." : "Rechazaste el pedido. Le contamos a la sucursal por qué.";
  return volver("sucursal", await llamarApi(`/api/v1/solicitudes-sucursal/${id}/resolver`, { metodo: "POST", cuerpo, revision }), ok);
}
