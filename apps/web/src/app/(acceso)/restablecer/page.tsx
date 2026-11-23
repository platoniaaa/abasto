import { headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { llamarAuth } from "../../../lib/auth/manejador";

async function restablecer(datos: FormData) {
  "use server";
  const token = String(datos.get("token") ?? "");
  const clave = String(datos.get("clave") ?? "");
  const repetida = String(datos.get("repetida") ?? "");
  const volver = (error: string) => redirect(`/restablecer?token=${encodeURIComponent(token)}&error=${encodeURIComponent(error)}`);
  if (!token) redirect("/recuperar");
  if (clave !== repetida) volver("Las dos contraseñas no coinciden.");
  const cabeceras = new Headers(await headers());
  cabeceras.delete("cookie");
  const respuesta = await llamarAuth("/reset-password", { cuerpo: { newPassword: clave, token }, cabeceras });
  if (!respuesta.ok) {
    const cuerpo = (await respuesta.json().catch(() => null)) as { error?: { codigo?: string; mensaje?: string; campos?: { mensaje: string }[] } } | null;
    const codigo = cuerpo?.error?.codigo ?? "";
    if (/TOKEN/.test(codigo)) redirect("/recuperar?error=vencido");
    volver(cuerpo?.error?.campos?.[0]?.mensaje ?? cuerpo?.error?.mensaje ?? "No pudimos cambiar tu contraseña. Prueba de nuevo.");
  }
  // Better Auth cierra las otras sesiones al restablecer (revokeSessionsOnPasswordReset).
  redirect("/entrar?restablecida=1");
}

export default async function Restablecer({ searchParams }: { searchParams: Promise<{ token?: string; error?: string }> }) {
  const { token, error } = await searchParams;
  if (!token) {
    return (
      <>
        <h1>El enlace no sirve</h1>
        <p>Este enlace venció o ya se usó. Pide uno nuevo.</p>
        <Link className="btn" href="/recuperar">Pedir otro enlace</Link>
      </>
    );
  }
  return (
    <>
      <h1>Crea tu contraseña nueva</h1>
      <p className="sec">Al guardarla se cierran tus sesiones abiertas en otros equipos.</p>
      <form className="form-col" action={restablecer}>
        <input type="hidden" name="token" value={token} />
        <div className="campo">
          <label htmlFor="clave">Contraseña nueva</label>
          <input id="clave" name="clave" type="password" autoComplete="new-password" required minLength={8} />
        </div>
        <div className="campo">
          <label htmlFor="repetida">Repítela</label>
          <input id="repetida" name="repetida" type="password" autoComplete="new-password" required minLength={8} />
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
    </>
  );
}
