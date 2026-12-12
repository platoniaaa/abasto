import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { COOKIE_ACCESO_SOPORTE } from "../../../lib/api";
import { sesionActual } from "../../../lib/auth/sesion";
import { dejarAviso } from "../../../lib/aviso_pagina";

/** Texto fijo: la dirección no trae el aviso, así un enlace ajeno no puede mostrar un texto falso en el panel (revisión #49). */
const TEXTO_SOPORTE_TERMINADO = "Tu acceso de soporte terminó: venció o la empresa lo cortó. Si todavía lo necesitas, pide uno nuevo.";

/** 01 RF-ADM-041.CA6: el acceso venció o lo cortaron; se borra la cookie y se vuelve al panel con el aviso. Solo para el super-admin. */
export async function GET(peticion: Request) {
  const sesion = await sesionActual();
  if (!sesion?.esSuperAdmin) return NextResponse.redirect(new URL("/entrar", peticion.url));
  (await cookies()).delete(COOKIE_ACCESO_SOPORTE);
  await dejarAviso("/plataforma", { error: TEXTO_SOPORTE_TERMINADO });
  return NextResponse.redirect(new URL("/plataforma", peticion.url));
}
