import Link from "next/link";
import { redirect } from "next/navigation";

import { sesionActual } from "../../../lib/auth/sesion";
import { fechaLarga, VERSION_LEGAL } from "../../../legal/modelo";
import { llamarApi } from "../../../lib/api";
import type { SesionApi } from "../../../lib/entrada";
import { VERSIONES } from "../../../legal/versiones";
import { salir } from "../../(app)/acciones";
import { aceptar } from "./acciones";

const ERRORES: Record<string, string> = {
  falta: "Para seguir tienes que aceptar los términos y la política de privacidad.",
  version: "Los términos cambiaron mientras los leías. Vuelve a cargar esta página, lee la versión nueva y acéptala.",
  api: "No pudimos registrar tu aceptación. Inténtalo de nuevo.",
};

export default async function AceptarTerminos({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  const { error } = await searchParams;
  // Se muestra y se acepta la versión que rige en la API; esta web puede traer ya una posterior, o todavía no traer la nueva.
  const r = await llamarApi<SesionApi>("/api/v1/sesion");
  if (!r.ok) redirect("/entrar?error=sesion");
  const vigente = VERSIONES[r.datos.terminos_version_vigente];
  if (!vigente) return <p role="alert">Estamos publicando una versión nueva de los términos. Vuelve a cargar esta página en unos minutos.</p>;
  const [terminos, privacidad] = vigente.version === VERSION_LEGAL ? ["/terminos", "/privacidad"] : Array(2).fill(`/versiones-legales/${vigente.version}`);
  return (
    <>
      <h1>Un paso antes de seguir</h1>
      <p className="sec">
        Hola, {sesion.nombre || sesion.correo}. Para usar Abasto tienes que aceptar la versión {vigente.version} de los términos de servicio y de la política de privacidad,
        vigente desde el {fechaLarga(vigente.vigente_desde)}.
      </p>
      {vigente.cambios && <p className="sec">Si ya habías aceptado una versión anterior, esto cambia: {vigente.cambios}</p>}
      <form className="form-col" action={aceptar}>
        <input type="hidden" name="version" value={vigente.version} />
        <label className="check">
          <input type="checkbox" name="terminos" value="si" required />
          <span>
            Acepto los <Link href={terminos} target="_blank">términos de servicio</Link> y la <Link href={privacidad} target="_blank">política de privacidad</Link>
          </span>
        </label>
        {error && (
          <div className="error-campo" role="alert">
            {Object.hasOwn(ERRORES, error) ? ERRORES[error] : ERRORES.api}
          </div>
        )}
        <button className="btn" type="submit">
          Aceptar y seguir
        </button>
      </form>
      <form className="mt" action={salir}>
        <button className="btn fantasma peq" type="submit">
          Cerrar sesión
        </button>
      </form>
      <p className="sec">
        Si no quieres aceptarlos, puedes <Link href="/eliminar-cuenta">eliminar tu cuenta</Link>.
      </p>
    </>
  );
}
