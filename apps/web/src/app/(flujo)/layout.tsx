import "./flujo.css";

import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { sesionActual } from "../../lib/auth/sesion";
import { MarcoFlujo } from "./MarcoFlujo";

export default async function LayoutFlujo({ children }: { children: ReactNode }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar-local");
  return <MarcoFlujo correo={sesion.correo}>{children}</MarcoFlujo>;
}
