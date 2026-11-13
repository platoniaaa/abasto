"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useState } from "react";

import { salir } from "./acciones";
import { PanelAbastin, abrirAbastin } from "./PanelAbastin";

const ENLACES = [
  { ruta: "/inicio", texto: "Inicio", trazo: "M3 11l9-7 9 7v9a1 1 0 01-1 1h-5v-6H9v6H4a1 1 0 01-1-1z" },
  { ruta: "/sugerencias", texto: "Sugerencias", trazo: "M4 6h16M4 12h10M4 18h6M17 15l2 2 3-4" },
  { ruta: "/datos", texto: "Cargas", trazo: "M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3" },
  { ruta: "/ordenes", texto: "Órdenes de compra", trazo: "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6" },
  { ruta: "/indicadores", texto: "Indicadores", trazo: "M4 20V10M10 20V4M16 20v-7M22 20H2" },
  { ruta: "/configuracion", texto: "Configuración", trazo: "M12 15a3 3 0 100-6 3 3 0 000 6zM4 12h2M18 12h2M12 4v2M12 18v2" },
];
const TRAZO_ABASTIN = "M4 5h16v11H9l-5 4z";

function Icono({ trazo }: { trazo: string }) {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <path d={trazo} />
    </svg>
  );
}

export type Enlace = { ruta: string; texto: string; trazo: string };
/** Las entradas del menú que dependen del plan o del rol (B2 y B8): Traslados con la red, Plan y soporte para el Administrador. */
export const TRAZO_TRASLADOS = "M4 7h13l-3-3M20 17H7l3 3";
export const TRAZO_PLAN = "M4 5h16v14H4zM8 9h8M8 13h5";

export function MarcoFlujo({
  empresa,
  detalle,
  avisoAbastin,
  extras = [],
  soporte = null,
  children,
}: {
  empresa: string;
  detalle: string;
  avisoAbastin: string | null;
  extras?: Enlace[];
  soporte?: ReactNode;
  children: ReactNode;
}) {
  const actual = usePathname();
  const enlaces = [...ENLACES.slice(0, 4), ...extras.filter((e) => e.ruta === "/traslados"), ...ENLACES.slice(4, 5), ...extras.filter((e) => e.ruta !== "/traslados"), ...ENLACES.slice(5)];
  const [abierto, setAbierto] = useState(false);
  return (
    <div className="app">
      <a className="saltar" href="#contenido">
        Saltar al contenido
      </a>
      <nav className={abierto ? "lateral abierta" : "lateral"} id="lateral" aria-label="Menú principal">
        <Link className="marca" href="/inicio" aria-label="abasto, ir al inicio" onClick={() => setAbierto(false)}>
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
          <img src="/marca/abasto-logo-horizontal-crema.png" alt="" width={720} height={152} />
        </Link>
        <ul className="menu">
          {enlaces.map((e) => (
            <li key={e.ruta}>
              <Link href={e.ruta} aria-current={actual.startsWith(e.ruta) ? "page" : undefined} onClick={() => setAbierto(false)}>
                <Icono trazo={e.trazo} />
                {e.texto}
              </Link>
            </li>
          ))}
          <li>
            <button type="button" onClick={() => abrirAbastin()}>
              <Icono trazo={TRAZO_ABASTIN} />
              Abastin
            </button>
          </li>
        </ul>
      </nav>
      {abierto && <button className="velo" type="button" aria-label="Cerrar menú" onClick={() => setAbierto(false)} />}
      <div className="principal">
        <header className="barra">
          <button className="btn sec2 peq btn-menu" type="button" aria-controls="lateral" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
            Menú
          </button>
          <div>
            <div className="empresa">{empresa}</div>
            <div className="rol">{detalle}</div>
          </div>
          <div className="der">
            <button className="btn sec2 peq" type="button" aria-label="Abrir Abastin" onClick={() => abrirAbastin()}>
              <Icono trazo={TRAZO_ABASTIN} />
              <span className="txt-btn">Abastin</span>
            </button>
            <form action={salir}>
              <button className="btn fantasma peq" type="submit">
                Cerrar sesión
              </button>
            </form>
          </div>
        </header>
        {soporte}
        <main id="contenido" tabIndex={-1}>
          {children}
        </main>
        <footer className="pie">
          <span>Abasto · Montos en CLP sin IVA · Hora de Santiago</span>
          <Link href="/terminos">Términos de servicio</Link>
          <Link href="/privacidad">Política de privacidad</Link>
        </footer>
      </div>
      <PanelAbastin avisoInicial={avisoAbastin} />
    </div>
  );
}
