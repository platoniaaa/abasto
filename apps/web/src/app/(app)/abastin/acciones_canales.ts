"use server";

// El WhatsApp y el Teams de la propia persona para los avisos de Abastín (B10). Iniciar o quitar un canal es una acción delicada:
// si la persona escribe el código de su segunda clave, se verifica antes; la API decide si hacía falta.
import { revalidatePath } from "next/cache";

import { llamarApi } from "../../../lib/api";
import { verificarCodigoDeLaSesion } from "../../../lib/auth/codigo_sesion";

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
