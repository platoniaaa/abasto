"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useState } from "react";

const ENLACES = [
  { ruta: "/datos", texto: "Datos", trazo: "M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3" },
  { ruta: "/sugerencias", texto: "Sugerencias", trazo: "M4 6h16M4 12h10M4 18h6M17 15l2 2 3-4" },
  { ruta: "/ordenes", texto: "Órdenes de compra", trazo: "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6" },
];

export function MarcoFlujo({ correo, children }: { correo: string; children: ReactNode }) {
  const actual = usePathname();
  const [abierto, setAbierto] = useState(false);
  return (
    <div className="app" data-menu={abierto ? "abierto" : undefined}>
      <a className="saltar" href="#contenido">
        Saltar al contenido
      </a>
      <nav className="lateral" id="menu-lateral" aria-label="Principal">
        <Link className="marca" href="/datos" aria-label="abasto, ir a Datos" onClick={() => setAbierto(false)}>
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
          <img src="/marca/abasto-logo-horizontal-crema.png" alt="" width={720} height={152} />
        </Link>
        <ul className="menu">
          {ENLACES.map((e) => (
            <li key={e.ruta}>
              <Link href={e.ruta} aria-current={actual.startsWith(e.ruta) ? "page" : undefined} onClick={() => setAbierto(false)}>
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                  <path d={e.trazo} />
                </svg>
                {e.texto}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {abierto && <button className="velo" type="button" aria-label="Cerrar menú" onClick={() => setAbierto(false)} />}
      <div className="principal">
        <header className="barra">
          <button className="boton boton--secundario boton--pequeno boton-menu" type="button" aria-controls="menu-lateral" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
            Menú
          </button>
          <div className="barra__identidad">
            <span className="barra__empresa">{correo}</span>
          </div>
          <div className="barra__acciones">
            <Link className="boton boton--fantasma boton--pequeno" href="/entrar-local">
              Cambiar de empresa
            </Link>
          </div>
        </header>
        <div className="contenido flujo-contenido" id="contenido" tabIndex={-1}>
          {children}
        </div>
      </div>
    </div>
  );
}
