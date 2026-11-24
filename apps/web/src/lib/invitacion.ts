import "server-only";

import { obtenerAuth } from "./auth/servidor";
import { reportarError } from "./reportar";

// La invitación que la persona abrió antes de tener sesión: al entrar o crear su cuenta vuelve a esa página para unirse.
// Se guarda en una cookie HttpOnly para que el token no viaje en más URLs que la del correo. La cookie es del navegador, no de la
// persona: nadie la sigue sin confirmar antes, con `invitacionDeLaPersona`, que sirve y que es para su correo verificado.
export const COOKIE_INVITACION = "abasto_invitacion";

type InvitacionPublica = { correo: string; rol: string; empresa_nombre: string; invitada_por_nombre: string | null; vence_en: string };
type Consulta = { estado: "vigente"; datos: InvitacionPublica } | { estado: "no_sirve"; mensaje: string } | { estado: "sin_respuesta" };

const PLAZO_CONSULTA_MS = 3000;
const ESTADO_DEMASIADAS = 429;
const MENSAJE_NO_SIRVE = "Esta invitación ya no sirve. Pídele a quien te invitó que la reenvíe.";

/** `/consultar` es pública: el token va en el cuerpo y es su único control (07 RF-API-008; T12-1). Distingue «no sirve» de una falla pasajera. */
export async function consultarInvitacion(token: string): Promise<Consulta> {
  if (!/^[A-Za-z0-9_-]+$/.test(token)) return { estado: "no_sirve", mensaje: "El enlace no es válido." };
  try {
    const r = await fetch(`${obtenerAuth().config.urlApi}/api/v1/invitaciones/consultar`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ token }),
      cache: "no-store",
      signal: AbortSignal.timeout(PLAZO_CONSULTA_MS),
    });
    if (r.status >= 500 || r.status === ESTADO_DEMASIADAS) return { estado: "sin_respuesta" };
    const cuerpo = (await r.json().catch(() => null)) as (InvitacionPublica & { error?: { mensaje?: string } }) | null;
    if (!r.ok) return { estado: "no_sirve", mensaje: cuerpo?.error?.mensaje ?? MENSAJE_NO_SIRVE };
    return typeof cuerpo?.correo === "string" ? { estado: "vigente", datos: cuerpo } : { estado: "sin_respuesta" };
  } catch (error) {
    await reportarError(error);
    return { estado: "sin_respuesta" };
  }
}

type Persona = { correo: string; correoVerificado: boolean };

/** Si la invitación es para esta persona: su mismo correo, verificado. */
export function esParaLaPersona(invitacion: { correo: string }, persona: Persona): boolean {
  return persona.correoVerificado && invitacion.correo.toLowerCase() === persona.correo.toLowerCase();
}

export type InvitacionRecordada = { tipo: "ninguna" } | { tipo: "suya"; destino: string } | { tipo: "ajena"; deOtroCorreo: boolean } | { tipo: "sin_respuesta" };

/** Qué hacer con la invitación recordada: ir a ella solo si es «suya»; «ajena» (de otro correo, o que no sirve) se ignora y se olvida. */
export async function invitacionDeLaPersona(token: string | undefined, persona: Persona): Promise<InvitacionRecordada> {
  if (!token) return { tipo: "ninguna" };
  if (!persona.correoVerificado) return { tipo: "ajena", deOtroCorreo: false };
  const consulta = await consultarInvitacion(token);
  if (consulta.estado === "sin_respuesta") return { tipo: "sin_respuesta" };
  if (consulta.estado === "no_sirve") return { tipo: "ajena", deOtroCorreo: false };
  if (!esParaLaPersona(consulta.datos, persona)) return { tipo: "ajena", deOtroCorreo: true };
  return { tipo: "suya", destino: `/invitacion/${token}` };
}
