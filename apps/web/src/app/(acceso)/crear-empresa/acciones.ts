"use server";

import { createHash, randomUUID } from "node:crypto";

import { cookies, headers } from "next/headers";
import { redirect, unstable_rethrow } from "next/navigation";

import { llamarApi, type OpcionesLlamada } from "../../../lib/api";
import { copiarCookies, llamarAuth } from "../../../lib/auth/manejador";
import { RUTA_ACEPTAR_TERMINOS, type SesionApi, cookieDe, llamarApiConCookie } from "../../../lib/entrada";
import { COOKIE_INVITACION } from "../../../lib/invitacion";
import { type Presupuesto, presupuesto } from "../../../lib/plazo";
import { planDeInteres } from "../../../lib/plan_interes";
import { COOKIE_PLAN_INTERES } from "../../../lib/planes";
import { reportarError } from "../../../lib/reportar";
import { aplicarAEmpresa, guardarEnArranque, type Llamar } from "../../(app)/arranque/respuestas";
import type { CampoRegistro, EstadoRegistro } from "./estado";
import { MENSAJE_RUBRO, type Rubro, type Sistema, esRubro, sistemaDe } from "./negocio";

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

/**
 * El rubro y dónde registra sus ventas, con los mismos endpoints del arranque: la ficha de la empresa (como OB01 y OB05) y las
 * respuestas OB01 y OB05. Se detiene en la primera falla y la avisa al monitoreo; la empresa ya está creada, así que no la devuelve.
 */
async function guardarNegocio(llamar: Llamar, nombre: string, rubro: Rubro, sistema: Sistema | null, plazo: Presupuesto): Promise<void> {
  const fallo =
    (await aplicarAEmpresa(llamar, { rubro, ...sistema?.api }, plazo)) ??
    (await guardarEnArranque(llamar, "OB01", { nombre_fantasia: nombre, rubro }, plazo)) ??
    (sistema ? await guardarEnArranque(llamar, "OB05", { ...sistema.api }, plazo) : null);
  if (fallo !== null) await reportarError(new Error("El alta no pudo guardar el rubro o dónde registra sus ventas."));
}

/** Crea la empresa de quien tiene la sesión. Solo vuelve si algo falló: con lo escrito y elegido, para no pedirlo de nuevo. */
export async function registrar(_previo: EstadoRegistro, datos: FormData): Promise<EstadoRegistro> {
  const escrito = String(datos.get("empresa") ?? "");
  const nombre = escrito.trim();
  const rubro = datos.get("rubro");
  const sistema = sistemaDe(datos.get("sistema"));
  const recibida = String(datos.get("clave") ?? "");
  const semilla = ES_UUID.test(recibida) ? recibida : randomUUID();
  const conError = (error: string, clave = semilla, campo: CampoRegistro = null): EstadoRegistro => ({
    error,
    campo,
    empresa: escrito,
    rubro: esRubro(rubro) ? rubro : "",
    sistema: sistema?.valor ?? "",
    clave,
  });
  // Sin rubro no se crea: el ejemplo y las sugerencias parten de él. El formulario ya lo pide; esto cubre el envío sin JavaScript.
  if (!esRubro(rubro)) return conError(MENSAJE_RUBRO, semilla, "rubro");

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
    const campo = empresa.error.campos?.[0];
    const mensaje = campo?.mensaje ?? empresa.error.mensaje;
    return conError(mensaje, empresa.error.codigo === "IDEMPOTENCIA_EN_CURSO" ? semilla : randomUUID(), campo?.campo === "nombre_fantasia" ? "empresa" : null);
  }
  const cabeceras = new Headers(await headers());
  const activa = await intentar(() => llamarAuth("/organization/set-active", { cuerpo: { organizationId: empresa.datos.id }, cabeceras }));
  if (!activa?.ok) return conError("Tu empresa quedó creada, pero no pudimos abrirla. Vuelve a entrar.");
  const galletas = await cookies();
  copiarCookies(activa, galletas);
  galletas.delete(COOKIE_INVITACION);
  // En esta misma petición `headers()` no trae la cookie de la empresa recién abierta: lo que sigue la manda a mano.
  const cookie = [cookieDe(activa), cabeceras.get("cookie") ?? ""].filter(Boolean).join("; ");
  const elegido = planDeInteres(galletas.get(COOKIE_PLAN_INTERES)?.value, sesion.datos.usuario.correo);
  if (elegido) {
    // La portada con ?plan=… deja la solicitud real de 01 RF-PLAT-070, con el contacto de quien se registra. Si falla, la empresa ya está.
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
  const llamar: Llamar = <T>(ruta: string, opciones?: OpcionesLlamada) => llamarApiConCookie<T>(cookie, ruta, opciones);
  await intentar(() => guardarNegocio(llamar, nombre, rubro, sistema, queda));
  redirect("/arranque");
}
