import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { sesionActual } from "../../../lib/auth/sesion";
import { Activar } from "./Activar";

export const metadata: Metadata = { title: "Segunda clave · Abasto" };

const MOTIVOS: Record<string, string> = {
  duenos: "Los Administradores de una empresa necesitan una segunda clave para seguir.",
  plataforma: "El panel de Abasto necesita una segunda clave para entrar.",
};

/** Activar la segunda clave (2FA, B10): obligatoria para los dueños y para el panel /plataforma. */
export default async function SegundaClave({ searchParams }: { searchParams: Promise<{ motivo?: string }> }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (sesion.segundaClave) redirect(sesion.esSuperAdmin ? "/plataforma" : "/inicio");
  const { motivo } = await searchParams;
  return (
    <>
      <h1>Activa tu segunda clave</h1>
      <p className="sec">
        {MOTIVOS[motivo ?? ""] ?? "Protege tu cuenta con un código de tu celular, además de tu contraseña."} Cada vez que entres te
        pediremos el código de 6 dígitos de tu app.
      </p>
      <Activar />
    </>
  );
}
