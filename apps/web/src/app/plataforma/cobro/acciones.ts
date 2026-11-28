"use server";

import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { verificarCodigoDeLaSesion } from "../../../lib/auth/codigo_sesion";

type Resultado = { ok: boolean; error?: { mensaje: string; campos?: { mensaje: string }[] } };

const RUTA = "/plataforma/cobro";

function volver(r: Resultado, ok: string): never {
  const q = r.ok ? `ok=${encodeURIComponent(ok)}` : `error=${encodeURIComponent(r.error?.campos?.[0]?.mensaje ?? r.error?.mensaje ?? "Algo falló.")}`;
  redirect(`${RUTA}?${q}`);
}

const texto = (d: FormData, n: string) => String(d.get(n) ?? "").trim() || null;

/** Un número entero del formulario; vacío es `null` (un plan sin monto no se cobra). Lo demás lo valida la API. */
function entero(d: FormData, n: string): number | null {
  const v = texto(d, n);
  return v === null ? null : Number(v.replace(/\./g, ""));
}

/** Monto por plan, descuento y plazos del cobro mensual (spec 2026-11-27-cobro). Pide el código de la segunda clave. */
export async function guardarCobro(datos: FormData) {
  const codigo = await verificarCodigoDeLaSesion(String(datos.get("codigo_2fa") ?? ""));
  if (codigo && !codigo.ok) volver({ ok: false, error: { mensaje: codigo.error } }, "");
  const r = await llamarApi("/api/v1/plataforma/cobro", {
    metodo: "PUT",
    cuerpo: {
      montos_clp: { una_sucursal: entero(datos, "monto_una_sucursal"), pago: entero(datos, "monto_pago"), corporativo: entero(datos, "monto_corporativo") },
      descuento_pct: Number(texto(datos, "descuento_pct") ?? 0),
      dias_para_pagar: entero(datos, "dias_para_pagar") ?? 10,
      dias_mora: entero(datos, "dias_mora") ?? 15,
      dias_aviso_suspension: entero(datos, "dias_aviso_suspension"),
      motivo: texto(datos, "motivo") ?? "",
    },
    revision: entero(datos, "revision") ?? 0,
  });
  volver(r, "Guardé el cobro mensual.");
}

export async function marcarCobroPagado(id: string, revision: number) {
  volver(await llamarApi(`/api/v1/plataforma/cobros/${id}/marcar_pagado`, { metodo: "POST", revision, idempotencia: randomUUID() }), "Marqué el cobro como pagado.");
}

export async function anularCobro(id: string, revision: number, datos: FormData) {
  const r = await llamarApi(`/api/v1/plataforma/cobros/${id}/anular`, {
    metodo: "POST",
    revision,
    idempotencia: randomUUID(),
    cuerpo: { motivo: texto(datos, "motivo") ?? "" },
  });
  volver(r, "Anulé el cobro.");
}
