"use server";

import { createHash, randomUUID } from "node:crypto";

import { cookies, headers } from "next/headers";
import { redirect, unstable_rethrow } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { copiarCookies, llamarAuth } from "../../../lib/auth/manejador";
import { RUTA_ACEPTAR_TERMINOS, type SesionApi, cookieDe, llamarApiConCookie } from "../../../lib/entrada";
import { COOKIE_INVITACION } from "../../../lib/invitacion";
import { presupuesto } from "../../../lib/plazo";
import { planDeInteres } from "../../../lib/plan_interes";
import { COOKIE_PLAN_INTERES } from "../../../lib/planes";
import { reportarError } from "../../../lib/reportar";
import type { EstadoRegistro } from "./estado";

const ES_UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

const MENSAJE_FALLA = "No pudimos crear tu empresa. Prueba de nuevo.";

/** Corre algo que puede fallar sin aviso (red, base): lo manda al monitoreo y devuelve `null`. */
async function intentar<T>(paso: () => Promise<T>): Promise<T | null> {
  try {
    return await paso();
  } catch (error) {
    unstable_rethrow(error); // las redirecciones de Next.js no son errores
    await reportarError(error);
    return null;
  }
}

/** Una clave por intento de nombre: igual al reintentar el mismo, otra si cambia el nombre o la persona corrigió. */
function claveDelIntento(semilla: string, intento: string, nombre: string): string {
  const h = createHash("sha256").update(JSON.stringify([semilla, intento, nombre])).digest("hex");
  return [h.slice(0, 8), h.slice(8, 12), h.slice(12, 16), h.slice(16, 20), h.slice(20, 32)].join("-");
}

/** Crea la empresa de quien tiene la sesión. Solo vuelve si algo falló: con lo escrito, para no pedirlo de nuevo. */
export async function registrar(_previo: EstadoRegistro, datos: FormData): Promise<EstadoRegistro> {
  const escrito = String(datos.get("empresa") ?? "");
  const nombre = escrito.trim();
  const recibida = String(datos.get("clave") ?? "");
  const semilla = ES_UUID.test(recibida) ? recibida : randomUUID();
  const conError = (error: string, clave = semilla): EstadoRegistro => ({ error, empresa: escrito, desde: datos.get("desde") === "chat" ? "chat" : "formulario", clave });

  const queda = presupuesto();
  const sesion = await intentar(() => llamarApi<SesionApi>("/api/v1/sesion", { plazoMs: queda() }));
  if (!sesion) return conError(MENSAJE_FALLA);
  if (!sesion.ok) {
    if (sesion.estado < 500) redirect("/entrar");
    return conError(MENSAJE_FALLA);
  }
  // Quien entró con Google o Microsoft acepta los términos en su pantalla, explícitamente (01 RF-PLAT-002.CA1).
  if (sesion.datos.terminos_pendientes) redirect(RUTA_ACEPTAR_TERMINOS);
  // Ya tiene empresa (otra pestaña, o quedó creada y no se pudo abrir): se abre esa, no se crea otra.
  if (sesion.datos.empresas.length > 0) redirect("/entrar/continuar");
  const idempotencia = claveDelIntento(semilla, String(datos.get("intento") ?? ""), nombre);
  const empresa = await intentar(() => llamarApi<{ id: string }>("/api/v1/registro", { metodo: "POST", cuerpo: { nombre_fantasia: nombre }, idempotencia, plazoMs: queda() }));
  if (!empresa) return conError(MENSAJE_FALLA);
  if (!empresa.ok) {
    // Con un 5xx (o en curso) no se sabe si alcanzó a crearse: el reintento lleva la misma clave. Un rechazo queda guardado con la suya, así
    // que el próximo intento parte con otra.
    if (empresa.estado >= 500) return conError(MENSAJE_FALLA);
    const mensaje = empresa.error.campos?.[0]?.mensaje ?? empresa.error.mensaje;
    return conError(mensaje, empresa.error.codigo === "IDEMPOTENCIA_EN_CURSO" ? semilla : randomUUID());
  }
  const cabeceras = new Headers(await headers());
  const activa = await intentar(() => llamarAuth("/organization/set-active", { cuerpo: { organizationId: empresa.datos.id }, cabeceras }));
  if (!activa?.ok) return conError("Tu empresa quedó creada, pero no pudimos abrirla. Vuelve a entrar.");
  const galletas = await cookies();
  copiarCookies(activa, galletas);
  galletas.delete(COOKIE_INVITACION);
  const elegido = planDeInteres(galletas.get(COOKIE_PLAN_INTERES)?.value, sesion.datos.usuario.correo);
  if (elegido) {
    // La portada con ?plan=… deja la solicitud real de 01 RF-PLAT-070, con el contacto de quien se registra. Si falla, la empresa ya está.
    const cookie = [cookieDe(activa), cabeceras.get("cookie") ?? ""].filter(Boolean).join("; ");
    const solicitud = await intentar(() =>
      llamarApiConCookie(cookie, "/api/v1/solicitudes_plan_pago", {
        plazoMs: queda(),
        metodo: "POST",
        idempotencia: randomUUID(),
        cuerpo: { contacto_nombre: sesion.datos.usuario.nombre || "Administrador", contacto_correo: sesion.datos.usuario.correo, plan_codigo: elegido },
      }),
    );
    if (solicitud?.ok) galletas.delete(COOKIE_PLAN_INTERES);
  }
  redirect("/arranque");
}
