"use server";

// Activar la segunda clave (B10): 1) contraseña -> Better Auth devuelve el `otpauth://` y los códigos de respaldo; 2) el primer
// código de la app confirma y deja `twoFactorEnabled`. Ningún error muestra el texto de Better Auth.
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { copiarCookies, llamarAuth } from "../../../lib/auth/manejador";
import { limpiarCodigo, secretoDeUri } from "../../../lib/auth/segunda_clave";
import { qrComoSvg } from "../../../lib/qr";
import { destinoTrasActivar } from "./destino";

export type QrSegundaClave = { vista: string; trazo: string };

export type EstadoActivacion =
  | { paso: "contrasena"; error?: string }
  | { paso: "codigo"; uri: string; secreto: string; qr: QrSegundaClave | null; respaldo: string[]; error?: string };

const ESTADO_DEMASIADAS = 429;

/** El QR del `otpauth://`, dibujado en el servidor (la clave no sale a ningún generador de afuera). Si no cabe, queda la clave escrita. */
function qrDe(uri: string): QrSegundaClave | null {
  try {
    return qrComoSvg(uri);
  } catch {
    return null;
  }
}

export async function iniciarActivacion(_previo: EstadoActivacion, datos: FormData): Promise<EstadoActivacion> {
  const contrasena = String(datos.get("clave") ?? "");
  if (!contrasena) return { paso: "contrasena", error: "Escribe tu contraseña." };
  const r = await llamarAuth("/two-factor/enable", { cuerpo: { password: contrasena, issuer: "Abasto" }, cabeceras: await headers() });
  if (!r.ok) {
    const error = r.status === ESTADO_DEMASIADAS ? "Hiciste muchos intentos. Espera un momento." : "La contraseña no es correcta.";
    return { paso: "contrasena", error };
  }
  const cuerpo = (await r.json().catch(() => null)) as { totpURI?: string; backupCodes?: string[] } | null;
  const uri = cuerpo?.totpURI ?? "";
  const secreto = secretoDeUri(uri);
  if (!secreto) return { paso: "contrasena", error: "No pudimos preparar la segunda clave. Vuelve a intentarlo." };
  return { paso: "codigo", uri, secreto, qr: qrDe(uri), respaldo: cuerpo?.backupCodes ?? [] };
}

export async function confirmarActivacion(previo: EstadoActivacion, datos: FormData): Promise<EstadoActivacion> {
  if (previo.paso !== "codigo") return previo;
  const codigo = limpiarCodigo(String(datos.get("codigo") ?? ""));
  if (codigo?.tipo !== "totp") return { ...previo, error: "Escribe los 6 dígitos que muestra tu app." };
  const r = await llamarAuth("/two-factor/verify-totp", { cuerpo: { code: codigo.codigo }, cabeceras: await headers() });
  if (!r.ok) return { ...previo, error: "El código no es correcto o ya cambió. Prueba con el que muestra ahora tu app." };
  copiarCookies(r, await cookies());
  redirect(destinoTrasActivar(String(datos.get("motivo") ?? "")));
}
