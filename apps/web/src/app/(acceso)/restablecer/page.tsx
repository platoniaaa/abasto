import "../../../componentes/acceso/acceso.css";

import type { Metadata } from "next";
import { headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { CLAVES_AUTH } from "../../../lib/auth/claves_auth.generado";
import { llamarAuth } from "../../../lib/auth/manejador";
import { dejarAviso, tomarAviso } from "../../../lib/aviso_pagina";

export const metadata: Metadata = { title: "Crea tu contraseña nueva" };

async function restablecer(datos: FormData) {
  "use server";
  const token = String(datos.get("token") ?? "");
  const clave = String(datos.get("clave") ?? "");
  const repetida = String(datos.get("repetida") ?? "");
  // Tercera vuelta (#6): el error va en la cookie del aviso; la dirección solo lleva el enlace.
  const volver = async (error: string): Promise<never> => {
    await dejarAviso("/restablecer", { error });
    redirect(`/restablecer?token=${encodeURIComponent(token)}`);
  };
  if (!token) redirect("/recuperar");
  if (clave !== repetida) await volver("Las dos contraseñas no coinciden.");
  const cabeceras = new Headers(await headers());
  cabeceras.delete("cookie");
  const respuesta = await llamarAuth("/reset-password", { cuerpo: { newPassword: clave, token }, cabeceras });
  if (!respuesta.ok) {
    const cuerpo = (await respuesta.json().catch(() => null)) as { error?: { codigo?: string; mensaje?: string; campos?: { mensaje: string }[] } } | null;
    const codigo = cuerpo?.error?.codigo ?? "";
    if (/TOKEN/.test(codigo)) redirect("/recuperar?error=vencido");
    await volver(cuerpo?.error?.campos?.[0]?.mensaje ?? cuerpo?.error?.mensaje ?? "No pudimos cambiar tu contraseña. Prueba de nuevo.");
  }
  // Better Auth cierra las otras sesiones al restablecer (revokeSessionsOnPasswordReset).
  redirect("/entrar?restablecida=1");
}

export default async function Restablecer({ searchParams }: { searchParams: Promise<{ token?: string }> }) {
  const { token } = await searchParams;
  const { error } = await tomarAviso("/restablecer");
  if (!token) {
    return (
      <div className="cuenta">
        <div className="cuenta__cabeza">
          <h1>El enlace no sirve</h1>
          <p className="sin-margen">Este enlace venció o ya se usó. Pide uno nuevo y ábrelo antes de una hora.</p>
        </div>
        <Link className="btn" href="/recuperar">
          Pedir otro enlace
        </Link>
      </div>
    );
  }
  return (
    <div className="cuenta">
      <div className="cuenta__cabeza">
        <h1>Crea tu contraseña nueva</h1>
        <p className="sec sin-margen">Al guardarla se cierran tus sesiones abiertas en otros equipos y entras con ella.</p>
      </div>
      <form className="form-col" action={restablecer}>
        <input type="hidden" name="token" value={token} />
        <div className="campo">
          <label htmlFor="clave">Contraseña nueva</label>
          <input
            id="clave"
            name="clave"
            type="password"
            autoComplete="new-password"
            required
            minLength={CLAVES_AUTH.contrasena_largo_min}
            aria-describedby="clave-ayuda"
          />
          <p className="campo__ayuda" id="clave-ayuda">
            Al menos {CLAVES_AUTH.contrasena_largo_min} caracteres. No puede ser tu correo.
          </p>
        </div>
        <div className="campo">
          <label htmlFor="repetida">Repítela</label>
          <input id="repetida" name="repetida" type="password" autoComplete="new-password" required minLength={CLAVES_AUTH.contrasena_largo_min} />
        </div>
        {error && (
          <div className="error-campo" role="alert">
            {error}
          </div>
        )}
        <button className="btn" type="submit">
          Guardar contraseña
        </button>
      </form>
    </div>
  );
}
