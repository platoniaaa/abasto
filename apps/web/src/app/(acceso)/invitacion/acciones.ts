"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { COOKIE_INVITACION } from "../../../lib/invitacion";

/** Se olvida el enlace en este navegador (la invitación sigue vigente en su correo); `/crear-empresa` manda a cada quien a su pantalla. */
export async function seguirSinUnirme() {
  (await cookies()).delete(COOKIE_INVITACION);
  redirect("/crear-empresa");
}
