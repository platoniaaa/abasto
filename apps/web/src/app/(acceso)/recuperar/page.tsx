import { cookies, headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { enlaceLocal } from "../../../lib/auth/enlace_local";
import { CLAVES_AUTH } from "../../../lib/auth/claves_auth.generado";
import { llamarAuth } from "../../../lib/auth/manejador";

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

export default async function Recuperar({ searchParams }: { searchParams: Promise<{ enviado?: string; error?: string }> }) {
  const { enviado, error } = await searchParams;
  if (enviado) {
    const correo = (await cookies()).get(CORREO_RECUPERACION)?.value;
    const enlace = correo ? enlaceLocal(correo, "recuperacion") : null;
    return (
      <>
        <h1>Revisa tu correo</h1>
        <p>Si hay una cuenta con ese correo, te enviamos un enlace para crear una contraseña nueva. Vence en {CLAVES_AUTH.recuperacion_contrasena_vigencia_minutos} minutos.</p>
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
      </>
    );
  }
  return (
    <>
      <h1>Recupera tu contraseña</h1>
      <p className="sec">Escribe el correo con que entras a Abasto y te mandamos un enlace para crear una contraseña nueva.</p>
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
    </>
  );
}
