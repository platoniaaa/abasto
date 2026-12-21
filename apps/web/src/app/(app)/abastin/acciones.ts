"use server";

// Las acciones de la bandeja «Abasto te trae». La API vuelve a comprobar cada permiso; aprobar pide la marca «dale», que solo
// manda el botón que aprieta la persona (05 RF-ABA-141).
import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { dejarAviso } from "../../../lib/aviso_pagina";
import { verificarCodigoDeLaSesion } from "../../../lib/auth/codigo_sesion";

import { type RespuestaPregunta, TEXTO_ELIGE_CANAL } from "./companero";
import type { Envio } from "./tipos";

type Resultado = { ok: true; datos?: unknown } | { ok: false; error: { mensaje: string; campos?: { mensaje: string }[] } };

function volver(r: Resultado, ok: string, destino = "/abastin"): never {
  const separador = destino.includes("?") ? "&" : "?";
  if (!r.ok) redirect(`${destino}${separador}error=${encodeURIComponent(r.error.campos?.[0]?.mensaje ?? r.error.mensaje)}`);
  redirect(`${destino}${separador}ok=${encodeURIComponent(ok)}`);
}

/** Para las páginas de enlace (`/aprobar/<token>`, `/ahora-no/<token>`): el aviso va en una cookie, no en la dirección. */
async function volverConAviso(r: Resultado, ok: string, ruta: string): Promise<never> {
  await dejarAviso(ruta, r.ok ? { ok } : { error: r.error.campos?.[0]?.mensaje ?? r.error.mensaje });
  redirect(ruta);
}

export async function revisarAhora(destino: string) {
  const r = await llamarApi<{ mensaje: string }>("/api/v1/abastin/revision", { metodo: "POST" });
  volver(r, r.ok ? `Revisé tus datos. ${r.datos.mensaje}` : "", destino);
}

/** `revision` es la de la OC que mostraba la pantalla: si cambió después, la API no la aprueba. */
export async function aprobar(orden: string, revision: number) {
  const r = await llamarApi<Envio>(`/api/v1/abastin/propuestas/${orden}/aprobar`, { metodo: "POST", cuerpo: { confirmacion: "dale" }, revision });
  volver(r, r.ok ? r.datos.mensaje : "");
}

export async function enviarCorreo(orden: string) {
  const r = await llamarApi<Envio>(`/api/v1/ordenes/${orden}/enviar_correo`, { metodo: "POST" });
  volver(r, r.ok ? r.datos.mensaje : "");
}

export async function rechazar(orden: string, datos: FormData) {
  const r = await llamarApi(`/api/v1/abastin/propuestas/${orden}/rechazar`, { metodo: "POST", cuerpo: { motivo: String(datos.get("motivo") ?? "").trim() } });
  volver(r, "Descartaste la propuesta. Queda en la actividad de Abasto con tu motivo.");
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
  volver(r, valor === "" ? "Apagaste la revisión diaria. «Revisar ahora» sigue disponible." : `Abasto revisará tus datos cada día a las ${valor}:00.`);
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
  volver(r, "Guardé cómo apruebas las propuestas de Abasto.");
}

function motivoDe(datos?: FormData): { motivo: string | null; texto: string | null } {
  const motivo = String(datos?.get("motivo") ?? "").trim();
  const texto = String(datos?.get("texto") ?? "").trim();
  return { motivo: motivo || null, texto: texto || null };
}

/** «dale» o «ahora no» desde un enlace (correo o WhatsApp). La API exige tu sesión y la misma marca que el botón; si no
 * apruebas, tu «dale» le pide el visto bueno a un Administrador. «No» ya no descarta: es «Ahora no» (05 RF-ABA-146). */
export async function responderEnlace(
  token: string,
  respuesta: "dale" | "no",
  canal: "correo" | "whatsapp" | "teams",
  destino: string,
  datos?: FormData,
) {
  const r = await llamarApi<{ mensaje: string }>("/api/v1/abastin/aprobacion/responder", {
    metodo: "POST",
    cuerpo: { token, respuesta, canal, confirmacion: respuesta === "dale" ? "dale" : null, ...(respuesta === "no" ? motivoDe(datos) : {}) },
  });
  await volverConAviso(r, r.ok ? r.datos.mensaje : "", destino);
}

/** La respuesta a «¿Envío la orden a X por $Y?» (05 RF-ABA-152). «Dale» manda la marca que solo pone este botón. */
export async function responderPregunta(orden: string, revision: number, respuesta: RespuestaPregunta, destino: string, datos?: FormData) {
  const r = await llamarApi<{ mensaje: string; url: string | null }>(`/api/v1/abastin/preguntas/${orden}/responder`, {
    metodo: "POST",
    cuerpo: { respuesta, revision, confirmacion: respuesta === "dale" ? "dale" : null, ...(respuesta === "ahora_no" ? motivoDe(datos) : {}) },
    idempotencia: randomUUID(),
  });
  if (r.ok && respuesta === "ajustar") redirect(`/ordenes/${orden}`);
  volver(r, r.ok ? r.datos.mensaje : "", destino);
}

/** «Ahora no» desde el enlace del correo: de un solo uso y vence; la orden no cambia. */
export async function responderAhoraNo(token: string, datos: FormData) {
  const r = await llamarApi<{ mensaje: string }>("/api/v1/abastin/ahora_no/responder", {
    metodo: "POST",
    cuerpo: { token, ...motivoDe(datos) },
  });
  await volverConAviso(r, r.ok ? r.datos.mensaje : "", `/ahora-no/${token}`);
}

/** «Quiero ajustarla» desde el correo: solo el botón de la página anota la respuesta y gasta el enlace; abrirla no hace nada. */
export async function ajustarPorEnlace(token: string) {
  const r = await llamarApi<{ orden_id: string }>("/api/v1/abastin/ajustar/responder", { metodo: "POST", cuerpo: { token } });
  if (r.ok) redirect(`/ordenes/${r.datos.orden_id}`);
  await dejarAviso(`/ajustar/${token}`, { error: r.error.campos?.[0]?.mensaje ?? r.error.mensaje });
  redirect(`/ajustar/${token}`);
}

/** El Administrador elige al encargado de compras y su reemplazo (05 RF-ABA-150). Pide confirmar que eres tú. */
export async function guardarEncargado(revision: number, datos: FormData) {
  const codigo = await verificarCodigoDeLaSesion(String(datos.get("codigo_2fa") ?? ""));
  if (codigo && !codigo.ok) redirect(`/configuracion?error=${encodeURIComponent(codigo.error)}`);
  const reemplazo = String(datos.get("reemplazo_id") ?? "");
  const r = await llamarApi("/api/v1/abastin/encargado", {
    metodo: "PUT",
    cuerpo: { principal_id: String(datos.get("principal_id") ?? ""), reemplazo_id: reemplazo || null },
    revision,
  });
  volver(r, "Guardé el encargado de compras. Abasto le hablará primero a esa persona.", "/configuracion");
}

/** Dónde te habla Abasto (05 RF-ABA-151): solo en la app, correo o WhatsApp. Cada persona elige el suyo. */
export async function guardarMiCanal(revision: number, datos: FormData) {
  // El perfil usa `ok` y `error` para sus correos: este bloque responde con los suyos.
  const codigo = await verificarCodigoDeLaSesion(String(datos.get("codigo_2fa") ?? ""));
  if (codigo && !codigo.ok) redirect(`/perfil?canal_error=${encodeURIComponent(codigo.error)}#mi-canal`);
  // Sin una opción marcada no se guarda nada: antes se guardaba «app» y la persona dejaba de recibir por su canal sin decidirlo.
  const canal = datos.get("canal");
  if (!canal) redirect(`/perfil?canal_error=${encodeURIComponent(TEXTO_ELIGE_CANAL)}#mi-canal`);
  const r = await llamarApi("/api/v1/abastin/mi_canal", { metodo: "PUT", cuerpo: { canal: String(canal) }, revision });
  if (!r.ok) redirect(`/perfil?canal_error=${encodeURIComponent(r.error.campos?.[0]?.mensaje ?? r.error.mensaje)}#mi-canal`);
  redirect("/perfil?canal=ok#mi-canal");
}
