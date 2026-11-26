"use server";

// Aceptar los términos y la privacidad antes de seguir: quien aceptó una versión anterior (01 RF-PLAT-007.CA3) y quien crea su cuenta
// con Google o Microsoft (RF-PLAT-002.CA1). Se manda la versión que la persona tuvo a la vista: si no es la vigente, la API responde
// 422 y se pide recargar. La API la guarda y la audita (`usuario.terminos_aceptados`), igual que el registro con correo.
import { randomUUID } from "node:crypto";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { type SesionApi, seguirTrasEntrar } from "../../../lib/entrada";
import { presupuesto } from "../../../lib/plazo";
import { reportarYSeguir } from "../../../lib/reportar";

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
