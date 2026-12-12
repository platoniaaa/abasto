"use server";

// Las acciones de la ficha del proveedor (confianza T3). La API vuelve a comprobar el permiso y la revisión (If-Match): si otra
// persona cambió el proveedor, responde «Alguien cambió este proveedor mientras tanto» y nada se guarda.
import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { ETIQUETAS, type EstadoCatalogo, textoDeError, valoresDe } from "../productos/catalogo";
import { cuerpoDeFicha, numero } from "./ficha";

type Resultado = { ok: true; datos?: unknown } | { ok: false; error: { mensaje: string; campos?: { mensaje: string }[] } };

function volver(r: Resultado, ok: string, destino: string): never {
  const separador = destino.includes("?") ? "&" : "?";
  if (!r.ok) redirect(`${destino}${separador}error=${encodeURIComponent(r.error.campos?.[0]?.mensaje ?? r.error.mensaje)}`);
  redirect(`${destino}${separador}ok=${encodeURIComponent(ok)}`);
}

const ficha = (proveedor: string) => `/proveedores/${proveedor}`;

export async function guardarFicha(proveedor: string, revision: number, datos: FormData) {
  const r = await llamarApi(`/api/v1/proveedores/${proveedor}`, { metodo: "PATCH", cuerpo: { ...cuerpoDeFicha(datos), origen: "persona" }, revision });
  volver(r, "Guardé los datos del proveedor.", ficha(proveedor));
}

export async function aceptarFrecuencia(proveedor: string, revision: number) {
  const r = await llamarApi<{ aviso: string | null }>(`/api/v1/proveedores/${proveedor}/frecuencia/aceptar`, { metodo: "POST", revision });
  volver(r, r.ok ? (r.datos.aviso ?? "Listo.") : "", ficha(proveedor));
}

export async function cambiarProducto(proveedor: string, producto: string, revision: number, datos: FormData) {
  // A la chilena, como los muestra la pantalla («1.000» es mil). Vacío vuelve al del proveedor. Lo que no se lee como número no se
  // manda: daría NaN, que viaja como null y borraría el mínimo propio del producto.
  const cuerpo: Record<string, unknown> = {};
  for (const campo of ["moq", "multiplo"]) {
    const v = String(datos.get(campo) ?? "").trim();
    const n = v === "" ? null : numero(v);
    if (n !== null && !Number.isFinite(n)) {
      redirect(`${ficha(proveedor)}?error=${encodeURIComponent(`${ETIQUETAS[campo]}: «${v}» no es un número. Escríbelo como 1.000 o 2,5.`)}`);
    }
    cuerpo[campo] = n;
  }
  if (datos.get("es_principal") === "on") cuerpo.es_principal = true;
  const r = await llamarApi(`/api/v1/proveedores/${proveedor}/productos/${producto}`, { metodo: "PATCH", cuerpo, revision });
  volver(r, "Guardé el producto.", ficha(proveedor));
}

export async function asociarProducto(proveedor: string, datos: FormData) {
  const codigo = String(datos.get("codigo") ?? "").trim();
  const r = await llamarApi(`/api/v1/proveedores/${proveedor}/productos`, { metodo: "POST", cuerpo: { codigo } });
  volver(r, `Agregué ${codigo} a los productos de este proveedor.`, ficha(proveedor));
}

export async function quitarProducto(proveedor: string, producto: string) {
  const r = await llamarApi<{ aviso: string | null }>(`/api/v1/proveedores/${proveedor}/productos/${producto}/quitar`, { metodo: "POST" });
  volver(r, r.ok ? (r.datos.aviso ?? "Quité el producto de este proveedor.") : "", ficha(proveedor));
}

/** Un proveedor nuevo con los datos de su ficha. Si algo está mal, vuelve con lo escrito y una clave nueva. */
export async function crearProveedor(_anterior: EstadoCatalogo, datos: FormData): Promise<EstadoCatalogo> {
  const clave = String(datos.get("clave") ?? "") || randomUUID();
  const cuerpo = { ...cuerpoDeFicha(datos), codigo: String(datos.get("codigo") ?? "").trim() };
  const r = await llamarApi<{ id: string; codigo: string }>("/api/v1/proveedores", { metodo: "POST", cuerpo, idempotencia: clave });
  if (!r.ok) return { error: textoDeError(r.error), valores: valoresDe(datos), clave: randomUUID() };
  redirect(`/proveedores/${r.datos.id}?ok=${encodeURIComponent(`Creé el proveedor ${r.datos.codigo}. Desde tu próximo cálculo, Abasto lo considera.`)}`);
}
