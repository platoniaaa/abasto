import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { CLAVES_AUTH } from "../../../lib/auth/claves_auth.generado";
import { metodoDeBaja } from "../../../lib/auth/cuenta_propia";
import { sesionActual } from "../../../lib/auth/sesion";
import { EliminarCuenta } from "../../(app)/perfil/FormulariosCuenta";

export const metadata: Metadata = { title: "Eliminar mi cuenta · Abasto" };

/** La baja para quien no llega al perfil: sin empresa, con los términos pendientes o con su empresa suspendida o por eliminar (01 RF-PLAT-007.CA3 y RF-PLAT-008). */
export default async function PaginaEliminarCuenta() {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  return (
    <>
      <h1>Eliminar mi cuenta</h1>
      <p className="sec">Entraste como {sesion.correo}.</p>
      {sesion.esSuperAdmin ? (
        <p>Una cuenta de super-admin no se elimina desde aquí.</p>
      ) : (
        <EliminarCuenta metodo={await metodoDeBaja(sesion)} minutos={CLAVES_AUTH.reautenticacion_vigencia_minutos} />
      )}
      <p className="mt">
        <Link href="/inicio">Volver a Abasto</Link>
      </p>
    </>
  );
}
