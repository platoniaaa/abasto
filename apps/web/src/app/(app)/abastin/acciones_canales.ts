"use server";

// El WhatsApp y el Teams de la propia persona para los avisos de Abastín (B10). Iniciar o quitar un canal es una acción delicada:
// si la persona escribe el código de su segunda clave, se verifica antes; la API decide si hacía falta.
import { revalidatePath } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { verificarCodigoDeLaSesion } from "../../../lib/auth/codigo_sesion";
import { qrComoSvg } from "../../../lib/qr";

import { COOKIE_RECORDATORIO_WHATSAPP } from "./recordatorio";

export type EstadoCanales = { mensaje?: string; error?: string; esperandoCodigo?: boolean; codigoTeams?: string };

type Fallo = { ok: false; error: { mensaje: string; campos?: { mensaje: string }[] } };
const textoDe = (r: Fallo) => r.error.campos?.[0]?.mensaje ?? r.error.mensaje;

async function confirmarIdentidad(datos: FormData): Promise<string | null> {
  const codigo = await verificarCodigoDeLaSesion(String(datos.get("codigo_2fa") ?? ""));
  return codigo && !codigo.ok ? codigo.error : null;
}

export async function pedirCodigoWhatsapp(_previo: EstadoCanales, datos: FormData): Promise<EstadoCanales> {
  const error = await confirmarIdentidad(datos);
  if (error) return { error };
  const r = await llamarApi<{ simulado: boolean }>("/api/v1/abastin/mis_canales/whatsapp", {
    metodo: "POST",
    cuerpo: { numero: String(datos.get("numero") ?? "").trim() },
  });
  if (!r.ok) return { error: textoDe(r) };
  revalidatePath("/abastin");
  return {
    esperandoCodigo: true,
    mensaje: r.datos.simulado
      ? "Te mandé el código a la bandeja simulada de WhatsApp (solo en local). Escríbelo aquí."
      : "Te mandé un código por WhatsApp. Escríbelo aquí; vence en 10 minutos.",
  };
}

export async function confirmarWhatsapp(_previo: EstadoCanales, datos: FormData): Promise<EstadoCanales> {
  const r = await llamarApi("/api/v1/abastin/mis_canales/whatsapp/confirmar", {
    metodo: "POST",
    cuerpo: { codigo: String(datos.get("codigo_whatsapp") ?? "").trim() },
  });
  if (!r.ok) return { esperandoCodigo: true, error: textoDe(r) };
  revalidatePath("/abastin");
  return { mensaje: "Listo: tu WhatsApp quedó verificado. Los avisos de Abastín te llegan ahí." };
}

export async function conectarTeams(_previo: EstadoCanales, datos: FormData): Promise<EstadoCanales> {
  const error = await confirmarIdentidad(datos);
  if (error) return { error };
  const r = await llamarApi<{ codigo: string }>("/api/v1/abastin/mis_canales/teams", { metodo: "POST" });
  if (!r.ok) return { error: textoDe(r) };
  return { codigoTeams: r.datos.codigo };
}

export async function quitarCanal(_previo: EstadoCanales, datos: FormData): Promise<EstadoCanales> {
  const error = await confirmarIdentidad(datos);
  if (error) return { error };
  const canal = String(datos.get("canal") ?? "");
  const r = await llamarApi("/api/v1/abastin/mis_canales/quitar", { metodo: "POST", cuerpo: { canal } });
  if (!r.ok) return { error: textoDe(r) };
  revalidatePath("/abastin");
  return { mensaje: canal === "teams" ? "Quité tu Teams de los avisos." : "Quité tu WhatsApp de los avisos." };
}

// ------------------------------------------------------------------------------------------------ WhatsApp con un toque

export type EnlaceWhatsapp = { url: string; texto: string; venceEn: string; simulado: boolean; qr: { vista: string; trazo: string } };
export type EstadoEnlace = { enlace?: EnlaceWhatsapp; error?: string };

/** «Conectar mi WhatsApp»: el enlace wa.me con el código de un solo uso, y su QR dibujado aquí (el código no sale a terceros). */
export async function pedirEnlaceWhatsapp(_previo: EstadoEnlace, datos: FormData): Promise<EstadoEnlace> {
  const error = await confirmarIdentidad(datos);
  if (error) return { error };
  const r = await llamarApi<{ url: string; texto: string; vence_en: string; simulado: boolean }>(
    "/api/v1/abastin/mis_canales/whatsapp/enlace",
    { metodo: "POST" },
  );
  if (!r.ok) return { error: textoDe(r) };
  return { enlace: { url: r.datos.url, texto: r.datos.texto, venceEn: r.datos.vence_en, simulado: r.datos.simulado, qr: qrComoSvg(r.datos.url) } };
}

export type EstadoRevision = { porConfirmar?: string; aviso?: string };

/** «Ya lo envié»: si llegó el mensaje con el código, el número que lo mandó (enmascarado) espera «¿Este es tu número?». */
export async function revisarEnlaceWhatsapp(): Promise<EstadoRevision> {
  const r = await llamarApi<{ whatsapp_por_confirmar: string | null; canales: { canal: string; verificado: boolean }[] }>(
    "/api/v1/abastin/mis_canales",
  );
  if (!r.ok) return { aviso: textoDe(r) };
  if (r.datos.whatsapp_por_confirmar) return { porConfirmar: r.datos.whatsapp_por_confirmar };
  return { aviso: "Todavía no me llega tu mensaje. Envíalo en WhatsApp y vuelve a apretar «Ya lo envié»." };
}

export type EstadoRespuestaEnlace = { mensaje?: string; error?: string };

/** Sí: vincula el número (con las mismas revisiones del webhook). No: lo descarta, junto con el código, y llega un correo. */
export async function responderEnlaceWhatsapp(_previo: EstadoRespuestaEnlace, datos: FormData): Promise<EstadoRespuestaEnlace> {
  const esMio = datos.get("es_mio") === "si";
  const r = await llamarApi("/api/v1/abastin/mis_canales/whatsapp/enlace/responder", { metodo: "POST", cuerpo: { es_mio: esMio } });
  if (!r.ok) return { error: textoDe(r) };
  revalidatePath("/abastin");
  revalidatePath("/configuracion");
  return {
    mensaje: esMio
      ? "Listo: tu WhatsApp quedó conectado. Abastín te escribió ahí."
      : "Listo, no conecté ese número y el código ya no sirve. Te mandé un correo. Pide un enlace nuevo cuando quieras.",
  };
}

export type EstadoInvitacion = { mensaje?: string; error?: string };

/** El administrador manda por correo a su equipo el enlace a «Conectar mi WhatsApp». No vincula ningún número. */
export async function invitarEquipoWhatsapp(): Promise<EstadoInvitacion> {
  const r = await llamarApi<{ mensaje: string }>("/api/v1/abastin/equipo/canales/invitar", { metodo: "POST", cuerpo: {} });
  if (!r.ok) return { error: textoDe(r) };
  return { mensaje: r.datos.mensaje };
}

/** «Ahora no» del recordatorio suave: no vuelve a aparecer en 14 días en este navegador. */
export async function ocultarRecordatorioWhatsapp(): Promise<void> {
  (await cookies()).set(COOKIE_RECORDATORIO_WHATSAPP, "oculto", { httpOnly: true, sameSite: "lax", path: "/", maxAge: 14 * 24 * 3600 });
  revalidatePath("/inicio");
}

/** Solo local: simula que un número le escribe a Abastín (el mismo procesamiento que el webhook firmado de Meta). */
export async function simularMensajeWhatsapp(datos: FormData): Promise<void> {
  const r = await llamarApi<{ aplicados: number }>("/api/v1/dev/whatsapp/entrante", {
    metodo: "POST",
    cuerpo: { numero: String(datos.get("numero") ?? "").trim(), texto: String(datos.get("texto") ?? "").trim() },
  });
  const destino = !r.ok
    ? `/dev/whatsapp?error=${encodeURIComponent(textoDe(r))}`
    : `/dev/whatsapp?ok=${encodeURIComponent(r.datos.aplicados ? "Abastín recibió tu mensaje." : "Abastín recibió tu mensaje, pero no aplicó nada.")}`;
  revalidatePath("/abastin");
  redirect(destino);
}
