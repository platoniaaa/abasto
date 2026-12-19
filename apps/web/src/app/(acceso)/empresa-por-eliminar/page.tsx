import { randomUUID } from "node:crypto";

import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { SinRespuesta } from "../../../componentes/acceso/SinRespuesta";
import { CamposIdentidad } from "../../../componentes/datos/CamposIdentidad";
import { Descargar } from "../../../componentes/datos/Descargar";
import { llamarApi } from "../../../lib/api";
import { confirmarIdentidad } from "../../../lib/auth/confirmar";
import { debeActivarSegundaClave, debeCodigoDeSesion, RUTA_CODIGO_DE_SESION, RUTA_SEGUNDA_CLAVE } from "../../../lib/auth/segunda_clave";
import { sesionActual } from "../../../lib/auth/sesion";
import type { Eliminacion } from "../../../lib/eliminacion";
import type { SesionApi } from "../../../lib/entrada";
import { type Actor, puede } from "../../../lib/permisos";
import { PLAZO_TOTAL_MS, presupuesto } from "../../../lib/plazo";
import { fechaHora } from "../../../lib/plataforma";
import { salir } from "../../(app)/acciones";
import { reportarYSeguir } from "../../../lib/reportar";

/** Segundos de la función en Vercel: cubre `PLAZO_TOTAL_MS`. */
export const maxDuration = 60;

export const metadata: Metadata = { title: "Empresa por eliminar" };

const RUTA = "/empresa-por-eliminar";

function conError(mensaje: string): never {
  redirect(`${RUTA}?error=${encodeURIComponent(mensaje)}`);
}

/** Cancela el borrado dentro del plazo (01 RF-PLAT-082.CA2). */
async function cancelarBorrado(revision: number, datos: FormData) {
  "use server";
  const error = await confirmarIdentidad(datos);
  if (error !== null) conError(error);
  const r = await llamarApi<Eliminacion>("/api/v1/empresa/cancelar_eliminacion", { metodo: "POST", revision, idempotencia: randomUUID(), plazoMs: PLAZO_TOTAL_MS }).catch(reportarYSeguir);
  if (!r) conError("Abasto no alcanzó a responder. Intenta de nuevo en un minuto; si el borrado ya se canceló, vas a llegar a Inicio.");
  if (!r.ok) conError(r.error.mensaje);
  redirect("/inicio");
}

/** La única pantalla de una empresa por eliminar (01 RF-PLAT-082.CA1). El enlace del correo llega aquí (CA5). */
export default async function EmpresaPorEliminar({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (sesion.esSuperAdmin) redirect("/plataforma");
  // Entró con Google o Microsoft sin el código: se le pide, en vez de «No pudimos abrir tu sesión» (revisión 12-12-2026 #8).
  if (debeCodigoDeSesion(sesion)) redirect(RUTA_CODIGO_DE_SESION);
  const queda = presupuesto();
  const s = await llamarApi<SesionApi>("/api/v1/sesion", { plazoMs: queda() }).catch(reportarYSeguir);
  if (!s) return <SinRespuesta ruta={RUTA} />;
  if (!s.ok || !s.datos.empresa_activa) redirect("/entrar?error=sesion");
  const empresa = s.datos.empresa_activa;
  if (empresa.estado !== "por_eliminar") redirect("/inicio");
  if (debeActivarSegundaClave({ ...sesion, esAdministrador: puede("soporte.autorizar", empresa.rol as Actor) })) redirect(`${RUTA_SEGUNDA_CLAVE}?motivo=duenos`);
  const { error } = await searchParams;
  const esAdmin = puede("empresa.borrado_cancelar", empresa.rol as Actor);
  const r = esAdmin ? await llamarApi<Eliminacion>("/api/v1/empresa/eliminacion", { plazoMs: queda() }).catch(reportarYSeguir) : undefined;
  if (r === null) return <SinRespuesta ruta={RUTA} />;
  if (r && !r.ok && r.error.codigo === "SEGUNDO_FACTOR_REQUERIDO") redirect("/entrar?error=sesion"); // la sesión no verificó el código
  return (
    <>
      <h1>
        {r?.ok && r.datos.eliminacion_programada_en
          ? `${empresa.nombre_fantasia} se eliminará el ${fechaHora(r.datos.eliminacion_programada_en)}.`
          : `${empresa.nombre_fantasia} está programada para eliminarse.`}
      </h1>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {!esAdmin && <p>Mientras tanto no puedes usar Abasto con esta empresa. Si fue un error, pídele a un Administrador que lo cancele.</p>}
      {r && !r.ok && <div className="aviso error" role="alert"><p>{r.error.mensaje}</p></div>}
      {r?.ok && (
        <>
          <p>
            Hasta esa fecha los datos siguen intactos, pero nadie de la empresa puede usar Abasto. Después se borran y no se puede deshacer;
            las copias de respaldo vencen solas a más tardar {r.datos.respaldo_dias} días después.
          </p>
          {r.datos.puede_cancelar ? (
            <form className="form-grid mb" action={cancelarBorrado.bind(null, r.datos.revision)}>
              <CamposIdentidad id="cancelar" segundaClave={sesion.segundaClave} />
              <div>
                <button className="btn" type="submit">
                  Cancelar el borrado
                </button>
              </div>
            </form>
          ) : (
            <p>El borrado ya no se puede cancelar desde aquí. Si necesitas ayuda, escríbenos.</p>
          )}
          <Descargar segundaClave={sesion.segundaClave} volver={RUTA} />
        </>
      )}
      {s.datos.terminos_pendientes && (
        <p className="mb">
          <Link href="/aceptar-terminos">Volver a los términos</Link>
        </p>
      )}
      <form action={salir}>
        <button className="btn sec2" type="submit">
          Cerrar sesión
        </button>
      </form>
      <p className="sec">
        También puedes <Link href="/eliminar-cuenta">eliminar tu cuenta</Link>.
      </p>
    </>
  );
}
