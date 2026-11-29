import "../../../componentes/acceso/acceso.css";

import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { enlaceLocal } from "../../../lib/auth/enlace_local";
import { CLAVES_AUTH } from "../../../lib/auth/claves_auth.generado";
import { llamarAuth } from "../../../lib/auth/manejador";

export const metadata: Metadata = { title: "Recupera tu contraseña" };

const CORREO_RECUPERACION = "abasto_correo_recuperacion";

async function pedir(datos: FormData) {
  "use server";
  const correo = String(datos.get("correo") ?? "").trim().toLowerCase();
  if (!correo) redirect("/recuperar?error=falta");
  const cabeceras = new Headers(await headers());
  cabeceras.delete("cookie");
  // La respuesta es la misma exista o no la cuenta: no se revela quién está registrado (06 RF-SEG-013.CA4).
  await llamarAuth("/request-password-reset", { cuerpo: { email: correo, redirectTo: "/restablecer" }, cabeceras });
  (await cookies()).set(CORREO_RECUPERACION, correo, { httpOnly: true, sameSite: "lax", maxAge: 3600, path: "/" });
  redirect("/recuperar?enviado=1");
}

/**
 * Pedir el enlace para crear una contraseña nueva. Con `?crear=1` (quien entró con Google y todavía no tiene contraseña) los textos
 * hablan de crearla; el enlace y el camino son los mismos.
 */
export default async function Recuperar({ searchParams }: { searchParams: Promise<{ enviado?: string; error?: string; crear?: string }> }) {
  const { enviado, error, crear } = await searchParams;
  if (enviado) {
    const correo = (await cookies()).get(CORREO_RECUPERACION)?.value;
    const enlace = correo ? enlaceLocal(correo, "recuperacion") : null;
    return (
      <div className="cuenta">
        <div className="cuenta__cabeza">
          <h1>Revisa tu correo</h1>
          <p className="sin-margen">
            Si hay una cuenta con ese correo, te enviamos un enlace para crear tu contraseña. Vence en {CLAVES_AUTH.recuperacion_contrasena_vigencia_minutos} minutos.
          </p>
        </div>
        <p className="sec">¿No llega? Revisa la carpeta de spam o de promociones, o pide otro enlace en unos minutos.</p>
        {enlace && (
          <div className="aviso info">
            <p>
              <strong>Solo ambiente local:</strong> <a className="link-local" href={enlace}>Crear mi contraseña nueva</a>
            </p>
          </div>
        )}
        <p className="sin-margen">
          <Link href="/entrar">Volver a entrar</Link>
        </p>
      </div>
    );
  }
  return (
    <div className="cuenta">
      <div className="cuenta__cabeza">
        <h1>{crear ? "Crea tu contraseña" : "Recupera tu contraseña"}</h1>
        <p className="sec sin-margen">
          {crear
            ? "Escribe el correo con que entras a Abasto y te mandamos un enlace para crear tu contraseña. Después puedes entrar con ella o como entras hoy."
            : "Escribe el correo con que entras a Abasto y te mandamos un enlace para crear una contraseña nueva."}
        </p>
      </div>
      <form className="form-col" action={pedir}>
        <div className="campo">
          <label htmlFor="correo">Correo</label>
          <input id="correo" name="correo" type="email" autoComplete="email" required />
        </div>
        {error && (
          <div className="error-campo" role="alert">
            {error === "vencido" ? "El enlace venció o ya se usó. Pide uno nuevo." : "Escribe tu correo."}
          </div>
        )}
        <button className="btn" type="submit">
          Enviarme el enlace
        </button>
        <p className="sin-margen">
          <Link href="/entrar">Volver a entrar</Link>
        </p>
      </form>
    </div>
  );
}
