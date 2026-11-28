"use server";

// Aceptar los términos y la privacidad antes de seguir: quien aceptó una versión anterior (01 RF-PLAT-007.CA3) y quien crea su cuenta
// con Google o Microsoft (RF-PLAT-002.CA1). Se manda la versión que la persona tuvo a la vista: si no es la vigente, la API responde
// 422 y se pide recargar. La API la guarda y la audita (`usuario.terminos_aceptados`), igual que el registro con correo.
import { randomUUID } from "node:crypto";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { copiarCookies, llamarAuth } from "../../../lib/auth/manejador";
import { type SesionApi, seguirTrasEntrar } from "../../../lib/entrada";
import { presupuesto } from "../../../lib/plazo";
import { reportarYSeguir } from "../../../lib/reportar";
import { empresasParaLlevarse } from "./empresas";

export async function aceptar(datos: FormData) {
  if (datos.get("terminos") !== "si") redirect("/aceptar-terminos?error=falta");
  const queda = presupuesto();
  const sesion = await llamarApi<SesionApi>("/api/v1/sesion", { plazoMs: queda() }).catch(reportarYSeguir);
  if (!sesion) redirect("/aceptar-terminos?error=api");
  if (!sesion.ok) redirect("/entrar?error=sesion");
  if (sesion.datos.terminos_pendientes) {
    const r = await llamarApi("/api/v1/usuarios/yo/aceptar_terminos", {
      metodo: "POST",
      cuerpo: { terminos_version: String(datos.get("version") ?? "") },
      idempotencia: randomUUID(),
      plazoMs: queda(),
    }).catch(reportarYSeguir);
    if (!r) redirect("/aceptar-terminos?error=api");
    if (!r.ok) redirect(`/aceptar-terminos?error=${r.error.codigo === "VALIDACION" ? "version" : "api"}`);
  }
  const cabeceras = new Headers(await headers());
  const galletas = await cookies();
  // Quien tenía una empresa abierta vuelve a ella y quien perdió esa membresía sigue en otra de las suyas, salvo que una invitación suya la
  // lleve a otra parte: lo decide el camino del ingreso.
  redirect(await seguirTrasEntrar(cabeceras.get("cookie") ?? "", cabeceras, galletas, queda));
}

/**
 * Abre, sin aceptar, otra empresa donde la persona es Administrador, para descargar sus datos o ver y cancelar su borrado
 * (07 RF-API-002.CA5; spec 2026-11-27-terminos). La empresa sale de `GET /sesion`, no del formulario: el `empresa_id` solo elige
 * entre las suyas. Better Auth valida la membresía al abrirla y la API la vuelve a validar en cada llamada. No toca la preferencia
 * de empresa (`POST /sesion/empresa_activa` exige los términos) y no cambia datos, así que no audita: exportar y cancelar sí lo hacen.
 */
export async function abrirEmpresa(datos: FormData) {
  const empresaId = String(datos.get("empresa") ?? "");
  const queda = presupuesto();
  const sesion = await llamarApi<SesionApi>("/api/v1/sesion", { plazoMs: queda() }).catch(reportarYSeguir);
  if (!sesion) redirect("/aceptar-terminos?error=api");
  if (!sesion.ok) redirect("/entrar?error=sesion");
  const cabeceras = new Headers(await headers());
  const galletas = await cookies();
  if (!sesion.datos.terminos_pendientes) redirect(await seguirTrasEntrar(cabeceras.get("cookie") ?? "", cabeceras, galletas, queda));
  const empresa = sesion.datos.usuario.es_super_admin ? undefined : empresasParaLlevarse(sesion.datos.empresas).find((e) => e.empresa_id === empresaId);
  if (!empresa) redirect("/aceptar-terminos?error=empresa");
  if (sesion.datos.empresa_activa?.id !== empresa.empresa_id) {
    const abierta = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: empresa.empresa_id }, cabeceras }).catch(reportarYSeguir);
    if (!abierta?.ok) redirect("/aceptar-terminos?error=empresa");
    copiarCookies(abierta, galletas);
  }
  redirect(empresa.estado === "por_eliminar" ? "/empresa-por-eliminar" : "/descargar-datos");
}
