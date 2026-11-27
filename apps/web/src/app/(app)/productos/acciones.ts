"use server";

// Crear y cambiar productos desde la app. La API vuelve a comprobar el permiso, las reglas de la planilla y la revisión
// (If-Match): si otra persona cambió el producto, responde «Alguien cambió este producto mientras tanto» y nada se guarda.
// Si algo está mal, el formulario vuelve con lo que la persona escribió y una clave nueva (la anterior ya quedó usada).
import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { type EstadoCatalogo, type Producto, cuerpoDeProducto, textoDeError, valoresDe } from "./catalogo";

function conError(error: { mensaje: string; campos?: { campo: string; mensaje: string }[] }, datos: FormData): EstadoCatalogo {
  return { error: textoDeError(error), valores: valoresDe(datos), clave: randomUUID() };
}

function aviso(destino: string, ok: string, plan?: string | null): never {
  const consulta = new URLSearchParams({ ok });
  if (plan) consulta.set("plan", plan);
  redirect(`${destino}?${consulta.toString()}`);
}

export async function crearProducto(_anterior: EstadoCatalogo, datos: FormData): Promise<EstadoCatalogo> {
  const clave = String(datos.get("clave") ?? "") || randomUUID();
  const r = await llamarApi<Producto>("/api/v1/productos", { metodo: "POST", cuerpo: cuerpoDeProducto(datos, true), idempotencia: clave });
  if (!r.ok) return conError(r.error, datos);
  aviso(`/productos/${r.datos.id}`, `Creé el producto ${r.datos.codigo}. Desde tu próximo cálculo, Abasto lo considera.`, r.datos.aviso_plan);
}

export async function guardarProducto(producto: string, revision: number, _anterior: EstadoCatalogo, datos: FormData): Promise<EstadoCatalogo> {
  const r = await llamarApi<Producto>(`/api/v1/productos/${producto}`, { metodo: "PATCH", cuerpo: cuerpoDeProducto(datos, false), revision });
  if (!r.ok) return conError(r.error, datos);
  aviso(`/productos/${producto}`, "Guardé los cambios. Se notan en tu próximo cálculo.");
}
