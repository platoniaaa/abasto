import { randomUUID } from "node:crypto";

import { cookies, headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { sesionActual } from "../../../lib/auth/sesion";
import { type SesionApi, seguirTrasEntrar } from "../../../lib/entrada";
import { COOKIE_INVITACION, destinoDeInvitacion } from "../../../lib/invitacion";

// Quien crea su cuenta con Google o Microsoft acepta aquí los términos y la privacidad, con la versión vigente, antes de seguir
// (01 RF-PLAT-002.CA1). La API la guarda y la audita (`usuario.terminos_aceptados`), igual que el registro con correo.
async function aceptar(datos: FormData) {
  "use server";
  if (datos.get("terminos") !== "si") redirect("/aceptar-terminos?error=falta");
  const sesion = await llamarApi<SesionApi>("/api/v1/sesion");
  if (!sesion.ok) redirect("/entrar?error=sesion");
  if (sesion.datos.terminos_pendientes) {
    const r = await llamarApi("/api/v1/usuarios/yo/aceptar_terminos", {
      metodo: "POST",
      cuerpo: { terminos_version: sesion.datos.terminos_version_vigente },
      idempotencia: randomUUID(),
    });
    if (!r.ok) redirect("/aceptar-terminos?error=api");
  }
  const cabeceras = new Headers(await headers());
  const galletas = await cookies();
  const invitacion = destinoDeInvitacion(galletas.get(COOKIE_INVITACION)?.value);
  redirect(await seguirTrasEntrar(cabeceras.get("cookie") ?? "", cabeceras, galletas, invitacion));
}

export default async function AceptarTerminos({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  const { error } = await searchParams;
  return (
    <>
      <h1>Un paso antes de seguir</h1>
      <p className="sec">Hola, {sesion.nombre || sesion.correo}. Para usar Abasto tienes que aceptar los términos y la política de privacidad.</p>
      <form className="form-col" action={aceptar}>
        <label className="check">
          <input type="checkbox" name="terminos" value="si" required />
          <span>
            Acepto los <Link href="/terminos" target="_blank">términos de servicio</Link> y la <Link href="/privacidad" target="_blank">política de privacidad</Link>
          </span>
        </label>
        {error && (
          <div className="error-campo" role="alert">
            {error === "falta" ? "Para seguir tienes que aceptar los términos y la política de privacidad." : "No pudimos registrar tu aceptación. Inténtalo de nuevo."}
          </div>
        )}
        <button className="btn" type="submit">
          Aceptar y seguir
        </button>
      </form>
    </>
  );
}
