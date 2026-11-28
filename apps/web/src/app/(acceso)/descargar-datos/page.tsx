import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { SinRespuesta } from "../../../componentes/acceso/SinRespuesta";
import { Descargar } from "../../../componentes/datos/Descargar";
import { llamarApi } from "../../../lib/api";
import { debeActivarSegundaClave, RUTA_SEGUNDA_CLAVE } from "../../../lib/auth/segunda_clave";
import { sesionActual } from "../../../lib/auth/sesion";
import type { SesionApi } from "../../../lib/entrada";
import { type Actor, puede } from "../../../lib/permisos";
import { PLAZO_TOTAL_MS } from "../../../lib/plazo";
import { reportarYSeguir } from "../../../lib/reportar";

/** Segundos de la función en Vercel: cubre `PLAZO_TOTAL_MS`. */
export const maxDuration = 60;

export const metadata: Metadata = { title: "Descargar los datos de la empresa · Abasto" };

const RUTA = "/descargar-datos";

/** La descarga para el Administrador que no acepta los términos nuevos: fuera de (app), cuyo marco los exige (07 RF-API-002.CA5; 06 RF-SEG-032). */
export default async function DescargarDatos({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (sesion.esSuperAdmin) redirect("/plataforma");
  const s = await llamarApi<SesionApi>("/api/v1/sesion", { plazoMs: PLAZO_TOTAL_MS }).catch(reportarYSeguir);
  if (!s) return <SinRespuesta ruta={RUTA} />;
  if (!s.ok || !s.datos.empresa_activa) redirect("/entrar/continuar");
  const empresa = s.datos.empresa_activa;
  if (empresa.estado === "por_eliminar") redirect("/empresa-por-eliminar");
  if (debeActivarSegundaClave({ ...sesion, esAdministrador: puede("soporte.autorizar", empresa.rol as Actor) })) redirect(`${RUTA_SEGUNDA_CLAVE}?motivo=duenos`);
  const { error } = await searchParams;
  return (
    <>
      <h1>Datos de {empresa.nombre_fantasia}</h1>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {puede("empresa.exportar", empresa.rol as Actor) ? (
        <Descargar segundaClave={sesion.segundaClave} volver={RUTA} />
      ) : (
        <p>Solo un Administrador de tu empresa puede descargar sus datos.</p>
      )}
      <p className="mt">
        {s.datos.terminos_pendientes ? <Link href="/aceptar-terminos">Volver a los términos</Link> : <Link href="/inicio">Volver a Abasto</Link>}
      </p>
    </>
  );
}
