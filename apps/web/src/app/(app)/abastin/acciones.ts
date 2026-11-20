"use server";

// Las acciones de la bandeja «Abastin propone». La API vuelve a comprobar cada permiso; aprobar pide la marca «dale», que solo
// manda el botón que aprieta la persona (05 RF-ABA-141).
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { verificarCodigoDeLaSesion } from "../../../lib/auth/codigo_sesion";

import type { Envio } from "./tipos";

type Resultado = { ok: true; datos?: unknown } | { ok: false; error: { mensaje: string; campos?: { mensaje: string }[] } };

function volver(r: Resultado, ok: string, destino = "/abastin"): never {
  const separador = destino.includes("?") ? "&" : "?";
  if (!r.ok) redirect(`${destino}${separador}error=${encodeURIComponent(r.error.campos?.[0]?.mensaje ?? r.error.mensaje)}`);
  redirect(`${destino}${separador}ok=${encodeURIComponent(ok)}`);
}

export async function revisarAhora(destino: string) {
  const r = await llamarApi<{ mensaje: string }>("/api/v1/abastin/revision", { metodo: "POST" });
  volver(r, r.ok ? `Revisé tus datos. ${r.datos.mensaje}` : "", destino);
}

export async function aprobar(orden: string) {
  const r = await llamarApi<Envio>(`/api/v1/abastin/propuestas/${orden}/aprobar`, { metodo: "POST", cuerpo: { confirmacion: "dale" } });
  volver(r, r.ok ? r.datos.mensaje : "");
}

export async function enviarCorreo(orden: string) {
  const r = await llamarApi<Envio>(`/api/v1/ordenes/${orden}/enviar_correo`, { metodo: "POST" });
  volver(r, r.ok ? r.datos.mensaje : "");
}

export async function rechazar(orden: string, datos: FormData) {
  const r = await llamarApi(`/api/v1/abastin/propuestas/${orden}/rechazar`, { metodo: "POST", cuerpo: { motivo: String(datos.get("motivo") ?? "").trim() } });
  volver(r, "Descartaste la propuesta. Queda en la actividad de Abastin con tu motivo.");
}

export async function ajustarLinea(orden: string, linea: string, revision: number, datos: FormData) {
  const motivo = String(datos.get("motivo") ?? "").trim();
  const r = await llamarApi(`/api/v1/ordenes/${orden}/lineas/${linea}`, {
    metodo: "PATCH",
    cuerpo: { cantidad: String(datos.get("cantidad") ?? "0"), motivo: motivo || null },
    revision,
  });
  volver(r, "Ajusté la línea. El total de la OC se recalculó con tu cantidad.");
}

export async function guardarCorreo(proveedor: string, destino: string, datos: FormData) {
  const correo = String(datos.get("correo_pedidos") ?? "").trim();
  const r = await llamarApi(`/api/v1/proveedores/${proveedor}/correo`, { metodo: "POST", cuerpo: { correo_pedidos: correo || null } });
  volver(r, correo ? "Guardé el correo de pedidos del proveedor." : "Borré el correo de pedidos del proveedor.", destino);
}

/** Por dónde se le pide al proveedor: correo, WhatsApp o su portal B2B. */
export async function guardarCanal(proveedor: string, destino: string, datos: FormData) {
  const canal = String(datos.get("canal_pedido") ?? "correo");
  const whatsapp = String(datos.get("whatsapp_pedidos") ?? "").trim();
  const portal = String(datos.get("portal_url") ?? "").trim();
  const r = await llamarApi(`/api/v1/proveedores/${proveedor}/canal`, {
    metodo: "POST",
    cuerpo: { canal_pedido: canal, whatsapp_pedidos: whatsapp || null, portal_url: portal || null },
  });
  const textos: Record<string, string> = { correo: "por correo", whatsapp: "por WhatsApp", portal: "en su portal" };
  volver(r, `Listo: a este proveedor se le pide ${textos[canal] ?? canal}.`, destino);
}

export async function enviarSeguimiento(orden: string, datos: FormData) {
  const nota = String(datos.get("nota") ?? "").trim();
  const r = await llamarApi<{ mensaje: string }>(`/api/v1/abastin/seguimiento/${orden}/enviar`, { metodo: "POST", cuerpo: { nota: nota || null } });
  volver(r, r.ok ? r.datos.mensaje : "");
}

export async function fijarHora(datos: FormData) {
  const valor = String(datos.get("hora") ?? "");
  const r = await llamarApi("/api/v1/abastin/configuracion", { metodo: "POST", cuerpo: { hora: valor === "" ? null : Number(valor) } });
  volver(r, valor === "" ? "Apagaste la revisión diaria. «Revisar ahora» sigue disponible." : `Abastin revisará tus datos cada día a las ${valor}:00.`);
}

export async function guardarAprobacion(datos: FormData) {
  // Cambiar el canal o el monto máximo pide el código de la segunda clave (B10): se verifica antes de guardar.
  const codigo = await verificarCodigoDeLaSesion(String(datos.get("codigo_2fa") ?? ""));
  if (codigo && !codigo.ok) redirect(`/abastin?error=${encodeURIComponent(codigo.error)}`);
  const hora = String(datos.get("hora") ?? "");
  const monto = String(datos.get("monto_maximo_clp") ?? "").trim();
  const todos = datos.get("todos") === "1";
  const r = await llamarApi("/api/v1/abastin/aprobacion", {
    metodo: "PUT",
    cuerpo: {
      canal: String(datos.get("canal") ?? "app"),
      aprobadores: todos ? null : datos.getAll("aprobadores").map(String),
      monto_maximo_clp: monto === "" ? null : Number(monto),
      dias: datos.getAll("dias").map(Number),
      hora: hora === "" ? null : Number(hora),
    },
    revision: Number(datos.get("revision") ?? 0),
  });
  volver(r, "Guardé cómo apruebas las propuestas de Abastin.");
}

/** «dale» o «no» desde un enlace (correo o WhatsApp). La API exige tu sesión, tu permiso de aprobar y la misma marca que el botón. */
export async function responderEnlace(token: string, respuesta: "dale" | "no", canal: "correo" | "whatsapp" | "teams", destino: string) {
  const r = await llamarApi<{ mensaje: string }>("/api/v1/abastin/aprobacion/responder", {
    metodo: "POST",
    cuerpo: { token, respuesta, canal, confirmacion: respuesta === "dale" ? "dale" : null },
  });
  volver(r, r.ok ? r.datos.mensaje : "", destino);
}
