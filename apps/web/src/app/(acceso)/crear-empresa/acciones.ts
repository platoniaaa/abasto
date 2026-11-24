"use server";

import { randomUUID } from "node:crypto";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { type OpcionesLlamada, type RespuestaApi, llamarApi } from "../../../lib/api";
import { copiarCookies, llamarAuth } from "../../../lib/auth/manejador";
import { RUTA_ACEPTAR_TERMINOS, type SesionApi, cookieDe, llamarApiConCookie } from "../../../lib/entrada";
import { COOKIE_PLAN_INTERES, planElegido } from "../../../lib/planes";
import type { EstadoRegistro } from "./estado";

const ES_UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** La API sin conexión se trata como un 503: el error se muestra en la conversación en vez de perderla. */
async function intentar<T>(ruta: string, opciones?: OpcionesLlamada): Promise<RespuestaApi<T>> {
  try {
    return await llamarApi<T>(ruta, opciones);
  } catch (error) {
    console.error("crear-empresa: no se pudo llamar a la API", error instanceof Error ? error.name : "desconocido");
    return { ok: false, estado: 503, error: { codigo: "ERROR_INTERNO", mensaje: "Algo falló de nuestro lado. Prueba de nuevo." }, cabeceras: new Headers() };
  }
}

/** Crea la empresa de quien tiene la sesión. Solo vuelve si algo falló: con lo escrito, para no pedirlo de nuevo. */
export async function registrar(_previo: EstadoRegistro, datos: FormData): Promise<EstadoRegistro> {
  const nombre = String(datos.get("empresa") ?? "");
  const desde = datos.get("desde") === "chat" ? "chat" : "formulario";
  const recibida = String(datos.get("clave") ?? "");
  // La misma clave en el mismo intento: un doble envío no crea dos empresas.
  const clave = ES_UUID.test(recibida) ? recibida : randomUUID();
  const sesion = await intentar<SesionApi>("/api/v1/sesion");
  if (!sesion.ok) {
    if (sesion.estado < 500) redirect("/entrar");
    return { error: sesion.error.mensaje, empresa: nombre, desde, clave };
  }
  // Quien entró con Google o Microsoft acepta los términos en su pantalla, explícitamente (01 RF-PLAT-002.CA1).
  if (sesion.datos.terminos_pendientes) redirect(RUTA_ACEPTAR_TERMINOS);
  // Ya tiene empresa (otra pestaña, o quedó creada y no se pudo abrir): se abre esa, no se crea otra.
  if (sesion.datos.empresas.length > 0) redirect("/entrar/continuar");
  const empresa = await intentar<{ id: string }>("/api/v1/registro", {
    metodo: "POST",
    cuerpo: { nombre_fantasia: nombre },
    idempotencia: clave,
  });
  if (!empresa.ok) {
    // Un rechazo (4xx) queda guardado con su clave: el próximo intento lleva otra. Con un 5xx no se sabe si alcanzó a crearse.
    const proxima = empresa.estado >= 400 && empresa.estado < 500 ? randomUUID() : clave;
    return { error: empresa.error.campos?.[0]?.mensaje ?? empresa.error.mensaje, empresa: nombre, desde, clave: proxima };
  }
  const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: empresa.datos.id }, cabeceras: new Headers(await headers()) });
  if (!activa.ok) return { error: "Tu empresa quedó creada, pero no pudimos abrirla. Vuelve a entrar.", empresa: nombre, desde, clave };
  const galletas = await cookies();
  copiarCookies(activa, galletas);
  const elegido = planElegido(galletas.get(COOKIE_PLAN_INTERES)?.value);
  if (elegido) {
    // La portada con ?plan=… deja la solicitud real de 01 RF-PLAT-070, con el contacto de quien se registra.
    const cookie = [cookieDe(activa), (await headers()).get("cookie") ?? ""].filter(Boolean).join("; ");
    const solicitud = await llamarApiConCookie(cookie, "/api/v1/solicitudes_plan_pago", {
      metodo: "POST",
      idempotencia: randomUUID(),
      cuerpo: { contacto_nombre: sesion.datos.usuario.nombre || "Administrador", contacto_correo: sesion.datos.usuario.correo, plan_codigo: elegido },
    });
    if (solicitud.ok) galletas.delete(COOKIE_PLAN_INTERES);
  }
  redirect("/arranque");
}
