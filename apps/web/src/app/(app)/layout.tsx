import "../maqueta.css";

import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { llamarApi } from "../../lib/api";
import { sesionActual } from "../../lib/auth/sesion";
import type { SesionApi } from "../../lib/entrada";
import type { Actor } from "../../lib/permisos";
import { MarcoFlujo } from "./MarcoFlujo";
import type { Uso } from "./PanelAbastin";

const ROLES: Record<string, string> = { administrador: "Administrador", comprador: "Comprador", encargado_sucursal: "Encargado de sucursal" };

export default async function LayoutFlujo({ children }: { children: ReactNode }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (!sesion.empresaActivaId) redirect("/crear-empresa");
  const datos = await llamarApi<SesionApi>("/api/v1/sesion");
  if (!datos.ok || !datos.datos.empresa_activa) redirect("/entrar?error=sesion");
  const empresa = datos.datos.empresa_activa;
  const abastin = await llamarApi<{ aviso: string | null; uso: Uso }>("/api/v1/abastin/estado");
  const plan = empresa.plan_codigo === "pago" ? "Plan Pago" : "Plan Gratis";
  return (
    <MarcoFlujo
      empresa={empresa.nombre_fantasia}
      detalle={`${sesion.nombre} · ${ROLES[empresa.rol] ?? empresa.rol} · ${plan}`}
      rol={empresa.rol as Actor}
      avisoAbastin={abastin.ok ? abastin.datos.aviso : null}
      usoAbastin={abastin.ok ? abastin.datos.uso : null}
    >
      {children}
    </MarcoFlujo>
  );
}
