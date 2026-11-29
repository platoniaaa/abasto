import "../../../componentes/acceso/acceso.css";

import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { SinRespuesta } from "../../../componentes/acceso/SinRespuesta";
import { debeActivarSegundaClave, RUTA_SEGUNDA_CLAVE } from "../../../lib/auth/segunda_clave";
import { sesionActual } from "../../../lib/auth/sesion";
import { fechaLarga, VERSION_LEGAL } from "../../../legal/modelo";
import { llamarApi } from "../../../lib/api";
import type { SesionApi } from "../../../lib/entrada";
import { type Actor, puede } from "../../../lib/permisos";
import { PLAZO_TOTAL_MS } from "../../../lib/plazo";
import { VERSIONES } from "../../../legal/versiones";
import { salir } from "../../(app)/acciones";
import { abrirEmpresa, aceptar } from "./acciones";
import { empresasParaLlevarse } from "./empresas";
import { reportarYSeguir } from "../../../lib/reportar";

export const metadata: Metadata = { title: "Acepta los términos" };

/** Segundos de la función en Vercel: cubre `PLAZO_TOTAL_MS`. */
export const maxDuration = 60;

const ERRORES: Record<string, string> = {
  falta: "Para seguir tienes que aceptar los términos y la política de privacidad.",
  version: "Los términos cambiaron mientras los leías. Vuelve a cargar esta página, lee la versión nueva y acéptala.",
  api: "No pudimos registrar tu aceptación. Inténtalo de nuevo.",
  empresa: "No pudimos abrir esa empresa. Vuelve a cargar esta página e inténtalo de nuevo; solo se abren las empresas donde eres Administrador.",
};

export default async function AceptarTerminos({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  const { error } = await searchParams;
  // Se muestra y se acepta la versión que rige en la API; esta web puede traer ya una posterior, o todavía no traer la nueva.
  const r = await llamarApi<SesionApi>("/api/v1/sesion", { plazoMs: PLAZO_TOTAL_MS }).catch(reportarYSeguir);
  if (!r) return <SinRespuesta ruta="/aceptar-terminos" />;
  if (!r.ok) redirect("/entrar?error=sesion");
  const vigente = VERSIONES[r.datos.terminos_version_vigente];
  if (!vigente) return <p role="alert">Estamos publicando una versión nueva de los términos. Vuelve a cargar esta página en unos minutos.</p>;
  const [terminos, privacidad] = vigente.version === VERSION_LEGAL ? ["/terminos", "/privacidad"] : Array(2).fill(`/versiones-legales/${vigente.version}`);
  const empresa = r.datos.empresa_activa;
  const propias = sesion.esSuperAdmin ? [] : empresasParaLlevarse(r.datos.empresas ?? []);
  const administraLaActiva = empresa ? puede("soporte.autorizar", empresa.rol as Actor) : false;
  const faltaSegundaClave = debeActivarSegundaClave({ ...sesion, esAdministrador: administraLaActiva || propias.length > 0 });
  return (
    <div className="cuenta">
      <div className="cuenta__cabeza">
      <h1>Un paso antes de seguir</h1>
      <p className="sec sin-margen">
        Hola, {sesion.nombre || sesion.correo}. Para usar Abasto tienes que aceptar la versión {vigente.version} de los términos de servicio y de la política de privacidad,
        vigente desde el {fechaLarga(vigente.vigente_desde)}.
      </p>
      </div>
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
      <form action={salir}>
        <button className="btn fantasma peq" type="submit">
          Cerrar sesión
        </button>
      </form>
      {propias.length > 0 && (
        <section aria-labelledby="llevarse">
          <h2 id="llevarse">Antes de aceptar, tus empresas</h2>
          <p className="sec">
            {propias.length === 1 ? "Eres Administrador de esta empresa" : "Eres Administrador de estas empresas"}: puedes descargar sus datos y, si
            está programada para eliminarse, ver o cancelar el borrado, sin aceptar esta versión.
          </p>
          <ul className="lista-limpia">
            {propias.map((e) => (
              <li key={e.empresa_id} className="fila-dato acciones-fila">
                <span>{e.nombre_fantasia}</span>
                <form action={abrirEmpresa}>
                  <input type="hidden" name="empresa" value={e.empresa_id} />
                  <button className="btn sec2 peq" type="submit">
                    {e.estado === "por_eliminar" ? "Ver el borrado, cancelarlo o descargar sus datos" : "Descargar sus datos"}
                  </button>
                </form>
              </li>
            ))}
          </ul>
        </section>
      )}
      <p className="sec">
        Si no quieres aceptarlos, puedes{" "}
        <Link href="/eliminar-cuenta">eliminar tu cuenta</Link>.
        {faltaSegundaClave && (
          <>
            {" "}
            Para descargar los datos de una empresa o cancelar su borrado, antes te pediremos{" "}
            <Link href={`${RUTA_SEGUNDA_CLAVE}?motivo=duenos`}>activar tu segunda clave</Link>.
          </>
        )}
      </p>
    </div>
  );
}
