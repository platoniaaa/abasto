import "server-only";

import { headers } from "next/headers";

import { obtenerAuth } from "./auth/servidor";
import { cabecerasDeIp } from "./ip_cliente";
import { PLAZO_AL_ENTRAR_MS, PLAZO_TOTAL_MS } from "./plazo";
import { reportarError } from "./reportar";

// La invitación que la persona abrió antes de tener sesión: al entrar o crear su cuenta vuelve a esa página para unirse.
// Se guarda en una cookie HttpOnly para que el token no viaje en más URLs que la del correo. La cookie es del navegador, no de la
// persona: nadie la sigue sin confirmar antes, con `invitacionDeLaPersona`, que sirve y que es para su correo verificado.
export const COOKIE_INVITACION = "abasto_invitacion";

type InvitacionPublica = { correo: string; rol: string; empresa_nombre: string; invitada_por_nombre: string | null; vence_en: string };
type Consulta = { estado: "vigente"; datos: InvitacionPublica } | { estado: "no_sirve"; mensaje: string } | { estado: "sin_respuesta"; demasiadas?: boolean };

/** La página de la invitación espera a que la API despierte (Render gratis tarda hasta un minuto). Cabe en su `maxDuration`. */
export const PLAZO_PAGINA_MS = PLAZO_TOTAL_MS;
const ENTRE_INTENTOS_MS = 2000;
const ESTADO_DEMASIADAS = 429;
const MENSAJE_NO_SIRVE = "Esta invitación ya no sirve. Pídele a quien te invitó que la reenvíe.";

/** `consultarInvitacion` hasta `PLAZO_PAGINA_MS`: repite las fallas pasajeras, que es como responde una API que está despertando. */
export async function esperarInvitacion(token: string): Promise<Consulta> {
  const limite = Date.now() + PLAZO_PAGINA_MS;
  for (let intento = 0; ; intento += 1) {
    const consulta = await consultarInvitacion(token, limite - Date.now(), intento === 0);
    if (consulta.estado !== "sin_respuesta" || consulta.demasiadas || limite - Date.now() <= ENTRE_INTENTOS_MS) return consulta;
    await new Promise((seguir) => setTimeout(seguir, ENTRE_INTENTOS_MS));
  }
}

/** La IP del visitante para la API (revisión 12-12-2026 #18): sin ella, `/consultar` contaba su límite por IP contra la de
 * salida de Vercel, compartida por todos, y un goteo de 60 por minuto dejaba a cada invitado real en «No pudimos revisar tu
 * invitación». Fuera de una solicitud (pruebas) no hay cabeceras que pasar. */
async function cabecerasDelVisitante(): Promise<Record<string, string>> {
  try {
    return cabecerasDeIp(await headers());
  } catch {
    return {};
  }
}

/** `/consultar` es pública: el token va en el cuerpo y es su único control (07 RF-API-008; T12-1). Distingue «no sirve» de una falla pasajera. */
export async function consultarInvitacion(token: string, plazoMs = PLAZO_AL_ENTRAR_MS, reportar = true): Promise<Consulta> {
  if (!/^[A-Za-z0-9_-]+$/.test(token)) return { estado: "no_sirve", mensaje: "El enlace no es válido." };
  try {
    const r = await fetch(`${obtenerAuth().config.urlApi}/api/v1/invitaciones/consultar`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json", ...(await cabecerasDelVisitante()) },
      body: JSON.stringify({ token }),
      cache: "no-store",
      signal: AbortSignal.timeout(plazoMs),
    });
    if (r.status >= 500 || r.status === ESTADO_DEMASIADAS) return { estado: "sin_respuesta", demasiadas: r.status === ESTADO_DEMASIADAS };
    const cuerpo = (await r.json().catch(() => null)) as (InvitacionPublica & { error?: { mensaje?: string } }) | null;
    if (!r.ok) return { estado: "no_sirve", mensaje: cuerpo?.error?.mensaje ?? MENSAJE_NO_SIRVE };
    return typeof cuerpo?.correo === "string" ? { estado: "vigente", datos: cuerpo } : { estado: "sin_respuesta" };
  } catch (error) {
    if (reportar) await reportarError(error); // en la espera, una sola vez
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
export async function invitacionDeLaPersona(token: string | undefined, persona: Persona, plazoMs?: number): Promise<InvitacionRecordada> {
  if (!token) return { tipo: "ninguna" };
  if (!persona.correoVerificado) return { tipo: "ajena", deOtroCorreo: false };
  const consulta = await consultarInvitacion(token, plazoMs);
  if (consulta.estado === "sin_respuesta") return { tipo: "sin_respuesta" };
  if (consulta.estado === "no_sirve") return { tipo: "ajena", deOtroCorreo: false };
  if (!esParaLaPersona(consulta.datos, persona)) return { tipo: "ajena", deOtroCorreo: true };
  return { tipo: "suya", destino: `/invitacion/${token}` };
}
