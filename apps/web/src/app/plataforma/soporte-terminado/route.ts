import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { COOKIE_ACCESO_SOPORTE } from "../../../lib/api";

/** 01 RF-ADM-041.CA6: el acceso venció o lo cortaron; se borra la cookie y se vuelve al panel con el aviso. */
export async function GET(peticion: Request) {
  (await cookies()).delete(COOKIE_ACCESO_SOPORTE);
  const mensaje = new URL(peticion.url).searchParams.get("mensaje") ?? "Tu acceso de soporte terminó.";
  return NextResponse.redirect(new URL(`/plataforma?error=${encodeURIComponent(mensaje)}`, peticion.url));
}
