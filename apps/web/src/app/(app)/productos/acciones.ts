"use server";

// Crear y cambiar productos desde la app. La API vuelve a comprobar el permiso, las reglas de la planilla y la revisión
// (If-Match): si otra persona cambió el producto, responde «Alguien cambió este producto mientras tanto» y nada se guarda.
// Si algo está mal, el formulario vuelve con lo que la persona escribió y una clave nueva (la anterior ya quedó usada).
import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { dejarAviso } from "../../../lib/aviso_pagina";
import { type EstadoCatalogo, type Producto, cuerpoDeProducto, textoDeError, valoresDe } from "./catalogo";

function conError(error: { mensaje: string; campos?: { campo: string; mensaje: string }[] }, datos: FormData): EstadoCatalogo {
  return { error: textoDeError(error), valores: valoresDe(datos), clave: randomUUID() };
}

async function aviso(destino: string, ok: string, plan?: string | null): Promise<never> {
  await dejarAviso(destino, { ok, plan: plan ?? undefined });
  redirect(destino);
}

async function fallo(destino: string, error: string): Promise<never> {
  await dejarAviso(destino, { error });
  redirect(destino);
}

export async function crearProducto(_anterior: EstadoCatalogo, datos: FormData): Promise<EstadoCatalogo> {
  const clave = String(datos.get("clave") ?? "") || randomUUID();
  const r = await llamarApi<Producto>("/api/v1/productos", { metodo: "POST", cuerpo: cuerpoDeProducto(datos, true), idempotencia: clave });
  if (!r.ok) return conError(r.error, datos);
  return aviso(`/productos/${r.datos.id}`, `Creé el producto ${r.datos.codigo}. Desde tu próximo cálculo, Abasto lo considera.`, r.datos.aviso_plan);
}

export async function guardarProducto(producto: string, revision: number, _anterior: EstadoCatalogo, datos: FormData): Promise<EstadoCatalogo> {
  const r = await llamarApi<Producto>(`/api/v1/productos/${producto}`, { metodo: "PATCH", cuerpo: cuerpoDeProducto(datos, false), revision });
  if (!r.ok) return conError(r.error, datos);
  return aviso(`/productos/${producto}`, "Guardé los cambios. Se notan en tu próximo cálculo.");
}

/** «Marcar como No reponer» (bloque 4): la API valida el motivo y no pisa otra regla del producto. */
export async function marcarNoReponer(producto: string, datos: FormData) {
  const texto = (campo: string) => String(datos.get(campo) ?? "").trim();
  const cuerpo = {
    sucursal_id: texto("sucursal_id") || null,
    motivo_codigo: texto("motivo_codigo"),
    motivo_texto: texto("motivo_texto") || null,
    vigente_desde: texto("vigente_desde") || null,
  };
  const r = await llamarApi(`/api/v1/productos/${producto}/no-reponer`, { metodo: "POST", cuerpo });
  if (!r.ok) return fallo(`/productos/${producto}`, textoDeError(r.error));
  return aviso(`/productos/${producto}`, "Listo, Abasto deja de sugerirlo desde esa fecha. Se nota en el próximo cálculo.");
}

/** «Volver a reponer»: borra la marca; la historia de ventas nunca se tocó. */
export async function volverAReponer(producto: string, politica: string) {
  const r = await llamarApi(`/api/v1/no-reponer/${politica}/deshacer`, { metodo: "POST" });
  if (!r.ok) return fallo(`/productos/${producto}`, textoDeError(r.error));
  return aviso(`/productos/${producto}`, "Listo, Abasto lo vuelve a considerar en el próximo cálculo.");
}
