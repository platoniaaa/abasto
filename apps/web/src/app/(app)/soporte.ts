"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { COOKIE_ACCESO_SOPORTE, llamarApi } from "../../lib/api";

/** "Salir" del modo soporte (01 RF-ADM-041.CA7): deja `soporte.sesion_terminada`, borra la cookie y vuelve a la ficha. */
export async function salirDeSoporte(empresaId: string) {
  await llamarApi("/api/v1/soporte/salir", { metodo: "POST" });
  (await cookies()).delete(COOKIE_ACCESO_SOPORTE);
  redirect(`/plataforma/empresas/${empresaId}`);
}
