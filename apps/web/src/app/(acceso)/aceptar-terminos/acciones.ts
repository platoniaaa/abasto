"use server";

// Aceptar los términos y la privacidad antes de seguir: quien aceptó una versión anterior (01 RF-PLAT-007.CA3) y quien crea su cuenta
// con Google o Microsoft (RF-PLAT-002.CA1). Se manda la versión que la persona tuvo a la vista: si no es la vigente, la API responde
// 422 y se pide recargar. La API la guarda y la audita (`usuario.terminos_aceptados`), igual que el registro con correo.
import { randomUUID } from "node:crypto";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { sesionActual } from "../../../lib/auth/sesion";
import { AVISO_OTRO_CORREO } from "../../../lib/aviso_invitacion";
import { type SesionApi, seguirTrasEntrar } from "../../../lib/entrada";
import { COOKIE_INVITACION, invitacionDeLaPersona } from "../../../lib/invitacion";

export async function aceptar(datos: FormData) {
  if (datos.get("terminos") !== "si") redirect("/aceptar-terminos?error=falta");
  const sesion = await llamarApi<SesionApi>("/api/v1/sesion");
  if (!sesion.ok) redirect("/entrar?error=sesion");
  if (sesion.datos.terminos_pendientes) {
    const r = await llamarApi("/api/v1/usuarios/yo/aceptar_terminos", {
      metodo: "POST",
      cuerpo: { terminos_version: String(datos.get("version") ?? "") },
      idempotencia: randomUUID(),
    });
    if (!r.ok) redirect(`/aceptar-terminos?error=${r.error.codigo === "VALIDACION" ? "version" : "api"}`);
  }
  const cabeceras = new Headers(await headers());
  const galletas = await cookies();
  // Quien estaba en una empresa que todavía puede abrir vuelve a ella, salvo que una invitación suya la lleve a otra parte. Si perdió esa
  // membresía (`empresa_activa` nula), el camino del ingreso elige otra de sus empresas.
  if (sesion.datos.empresa_activa && !sesion.datos.usuario.es_super_admin) {
    const persona = await sesionActual();
    const invitacion = persona ? await invitacionDeLaPersona(galletas.get(COOKIE_INVITACION)?.value, persona) : null;
    if (invitacion?.tipo === "suya") redirect(invitacion.destino);
    if (invitacion?.tipo === "ajena") galletas.delete(COOKIE_INVITACION);
    redirect(invitacion?.tipo === "ajena" && invitacion.deOtroCorreo ? `/inicio?aviso=${AVISO_OTRO_CORREO}` : "/inicio");
  }
  redirect(await seguirTrasEntrar(cabeceras.get("cookie") ?? "", cabeceras, galletas));
}
