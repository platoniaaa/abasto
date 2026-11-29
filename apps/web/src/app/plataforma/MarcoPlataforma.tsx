"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useState } from "react";

import { IconoArmazon, type NombreIcono } from "../../componentes/armazon/IconoArmazon";
import { salir } from "../(app)/acciones";

const ENLACES: { ruta: string; texto: string; icono: NombreIcono }[] = [
  { ruta: "/plataforma", texto: "Empresas", icono: "empresas" },
  { ruta: "/plataforma/solicitudes", texto: "Solicitudes", icono: "bandeja" },
  { ruta: "/plataforma/precios", texto: "Precios", icono: "precios" },
  { ruta: "/plataforma/cobro", texto: "Cobros", icono: "cobros" },
  { ruta: "/plataforma/agenda", texto: "Agenda", icono: "agenda" },
  { ruta: "/plataforma/whatsapp", texto: "WhatsApp", icono: "whatsapp" },
  { ruta: "/plataforma/tareas", texto: "Tareas automáticas", icono: "tareas" },
];

/** El armazón del panel, con el mismo comportamiento que el de la empresa: lateral fijo en escritorio, cajón en el teléfono. */
export function MarcoPlataforma({ nombre, abiertas, children }: { nombre: string; abiertas: number; children: ReactNode }) {
  const actual = usePathname();
  const [abierto, setAbierto] = useState(false);
  // «Empresas» es también la portada del panel y las fichas de cada empresa.
  const activo = (ruta: string) => (ruta === "/plataforma" ? actual === "/plataforma" || actual.startsWith("/plataforma/empresas") : actual.startsWith(ruta));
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
          {ENLACES.map((e) => (
            <li key={e.ruta}>
              <Link href={e.ruta} aria-current={activo(e.ruta) ? "page" : undefined} onClick={() => setAbierto(false)}>
                <IconoArmazon nombre={e.icono} />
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
        <p className="pie-lat">
          <span className="persona">{nombre}</span>
          <span>Super-admin</span>
        </p>
      </nav>
      {abierto && <button className="velo" type="button" aria-label="Cerrar menú" onClick={() => setAbierto(false)} />}
      <div className="principal">
        <header className="barra">
          <button className="btn sec2 peq btn-menu" type="button" aria-controls="lateral" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
            <IconoArmazon nombre="menu" />
            Menú
          </button>
          <div className="identidad">
            <div className="identidad-empresa">
              <span className="empresa">Panel del fundador</span>
            </div>
            <div className="rol">
              <span className="persona">{nombre}</span>
              <span>Super-admin</span>
            </div>
          </div>
          <div className="der">
            <form action={salir}>
              <button className="btn fantasma peq" type="submit">
                <IconoArmazon nombre="salir" />
                Cerrar sesión
              </button>
            </form>
          </div>
        </header>
        <main id="contenido" tabIndex={-1}>
          {children}
        </main>
        <footer className="pie">
          <span>Solo conteos y fechas: los datos comerciales se ven en modo soporte autorizado.</span>
        </footer>
      </div>
    </div>
  );
}
