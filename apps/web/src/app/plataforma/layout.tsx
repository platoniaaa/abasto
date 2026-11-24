import "../maqueta.css";
import "../plataforma.css";

import Link from "next/link";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { llamarApi } from "../../lib/api";
import { debeActivarSegundaClave, RUTA_SEGUNDA_CLAVE } from "../../lib/auth/segunda_clave";
import { sesionActual } from "../../lib/auth/sesion";
import { RUTA_ACEPTAR_TERMINOS } from "../../lib/entrada";
import { MarcoPlataforma } from "./MarcoPlataforma";

/** El panel del fundador (01 RF-ADM-001): solo el super-admin; a los demás, "No tienes permiso para ver esta página.". */
export default async function LayoutPlataforma({ children }: { children: ReactNode }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (!sesion.esSuperAdmin) {
    return (
      <main className="login-fondo">
        <div className="login tarjeta">
          <h1>No tienes permiso para ver esta página.</h1>
          <Link href="/inicio">Volver a Abasto</Link>
        </div>
      </main>
    );
  }
  if (debeActivarSegundaClave(sesion)) redirect(`${RUTA_SEGUNDA_CLAVE}?motivo=plataforma`);
  const r = await llamarApi<{ estado: string }[]>("/api/v1/plataforma/solicitudes_plan_pago");
  if (!r.ok && r.error.codigo === "TERMINOS_PENDIENTES") redirect(RUTA_ACEPTAR_TERMINOS); // 01 RF-PLAT-007.CA3
  const abiertas = r.ok ? r.datos.filter((s) => ["solicitada", "llamada_agendada", "integrando"].includes(s.estado)).length : 0;
  return (
    <MarcoPlataforma nombre={sesion.nombre} abiertas={abiertas}>
      {children}
    </MarcoPlataforma>
  );
}
