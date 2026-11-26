"use server";

// Guardar el modelo elegido en el selector (confianza T4). La API vuelve a comprobar el permiso y registra que fue decisión de
// la persona; si el piso o el mínimo que queda cubre de más, pide confirmarlo y la tabla vuelve con la casilla.
import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../../lib/api";
import { conParametros } from "./ruta";

/** `destino`: adónde volver al guardar; `tabla`: dónde está la tabla, para volver a ella si algo falta (por omisión, `destino`). */
export async function elegirModelo(productoIds: string[], destino: string, tabla: string | null, datos: FormData) {
  const modo = String(datos.get("modo") ?? "");
  const motivo = String(datos.get("motivo") ?? "").trim();
  // Las unidades del mínimo las escribe la persona (como en las planillas: «1.000» es mil); solo van con el mínimo fijo.
  const minimo = String(datos.get("minimo_fijo") ?? "").trim();
  const cuerpo = {
    alcance: "producto",
    producto_ids: productoIds,
    modo: modo === "" ? null : modo,
    motivo: motivo === "" ? null : motivo,
    confirmar_cobertura: datos.get("confirmar_cobertura") === "on",
    ...(modo === "minimo_fijo" && minimo !== "" ? { minimo_fijo: minimo } : {}),
  };
  const r = await llamarApi<{ cambiadas: number; mensaje: string }>("/api/v1/modelos/elegir", {
    metodo: "POST",
    cuerpo,
    idempotencia: randomUUID(),
  });
  if (!r.ok) {
    const confirmar = r.error.codigo === "CONFIRMACION_REQUERIDA" ? "1" : null;
    const error = r.error.campos?.[0]?.mensaje ?? r.error.mensaje;
    redirect(conParametros(tabla ?? destino, { modelos: "1", confirmar, error, ok: null }));
  }
  redirect(conParametros(destino, { modelos: null, confirmar: null, error: null, ok: r.datos.mensaje }));
}
