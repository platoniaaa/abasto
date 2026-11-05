import "./flujo.css";

import Link from "next/link";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { sesionActual } from "../../lib/auth/sesion";

export default async function LayoutFlujo({ children }: { children: ReactNode }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar-local");
  return (
    <div className="flujo">
      <nav aria-label="Principal">
        <strong>Abasto</strong>
        <Link href="/datos">1. Datos</Link>
        <Link href="/sugerencias">2. Sugerencias</Link>
        <Link href="/ordenes">3. Órdenes de compra</Link>
        <span>{sesion.correo}</span>
        <Link href="/entrar-local">Cambiar de empresa</Link>
      </nav>
      {children}
    </div>
  );
}
