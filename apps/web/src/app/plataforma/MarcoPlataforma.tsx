"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useState } from "react";

import { salir } from "../(app)/acciones";

/** El armazón del panel, con el mismo comportamiento que el de la empresa: lateral fijo en escritorio, cajón en el teléfono. */
export function MarcoPlataforma({ nombre, abiertas, children }: { nombre: string; abiertas: number; children: ReactNode }) {
  const actual = usePathname();
  const [abierto, setAbierto] = useState(false);
  const enlaces = [
    { ruta: "/plataforma", texto: "Empresas", activo: actual === "/plataforma" || actual.startsWith("/plataforma/empresas") },
    { ruta: "/plataforma/solicitudes", texto: "Solicitudes", activo: actual.startsWith("/plataforma/solicitudes") },
    { ruta: "/plataforma/precios", texto: "Precios", activo: actual.startsWith("/plataforma/precios") },
    { ruta: "/plataforma/cobro", texto: "Cobros", activo: actual.startsWith("/plataforma/cobro") },
    { ruta: "/plataforma/agenda", texto: "Agenda", activo: actual.startsWith("/plataforma/agenda") },
    { ruta: "/plataforma/whatsapp", texto: "WhatsApp", activo: actual.startsWith("/plataforma/whatsapp") },
    { ruta: "/plataforma/tareas", texto: "Tareas automáticas", activo: actual.startsWith("/plataforma/tareas") },
  ];
  return (
    <div className="app">
      <a className="saltar" href="#contenido">
        Saltar al contenido
      </a>
      <nav className={abierto ? "lateral abierta" : "lateral"} id="lateral" aria-label="Panel del fundador">
        <Link className="marca" href="/plataforma" aria-label="abasto, panel del fundador" onClick={() => setAbierto(false)}>
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
          <img src="/marca/abasto-logo-horizontal-crema.png" alt="" width={720} height={152} />
        </Link>
        <ul className="menu">
          {enlaces.map((e) => (
            <li key={e.ruta}>
              <Link href={e.ruta} aria-current={e.activo ? "page" : undefined} onClick={() => setAbierto(false)}>
                {e.texto}
                {e.ruta.endsWith("solicitudes") && abiertas > 0 && (
                  <span className="contador" aria-label={`${abiertas} abiertas`}>
                    {abiertas}
                  </span>
                )}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {abierto && <button className="velo" type="button" aria-label="Cerrar menú" onClick={() => setAbierto(false)} />}
      <div className="principal">
        <header className="barra">
          <button className="btn sec2 peq btn-menu" type="button" aria-controls="lateral" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
            Menú
          </button>
          <div>
            <div className="empresa">Panel del fundador</div>
            <div className="rol">{nombre} · Super-admin</div>
          </div>
          <div className="der">
            <form action={salir}>
              <button className="btn fantasma peq" type="submit">
                Cerrar sesión
              </button>
            </form>
          </div>
        </header>
        <main id="contenido" tabIndex={-1}>
          {children}
        </main>
        <footer className="pie">
          <span>Abasto · Panel del fundador · Solo conteos y fechas: los datos comerciales se ven en modo soporte autorizado.</span>
        </footer>
      </div>
    </div>
  );
}
