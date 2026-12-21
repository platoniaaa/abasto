"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

const SECCIONES = [
  { href: "#demo", texto: "Demo" },
  { href: "#pedido", texto: "Pedido de ejemplo" },
  { href: "#como-funciona", texto: "Cómo funciona" },
  { href: "#preguntas", texto: "Preguntas" },
];

/** La barra de arriba. En celular las secciones van en un menú que se cierra al elegir, al tocar afuera o con Escape. */
export function Barra() {
  const [abierta, setAbierta] = useState(false);
  const barra = useRef<HTMLElement>(null);
  const boton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!abierta) return;
    barra.current?.querySelector<HTMLElement>("nav a")?.focus({ preventScroll: true });
    const afuera = (e: Event) => {
      if (!barra.current?.contains(e.target as Node)) setAbierta(false);
    };
    const tecla = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setAbierta(false);
      boton.current?.focus();
    };
    document.addEventListener("click", afuera);
    document.addEventListener("focusin", afuera);
    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("click", afuera);
      document.removeEventListener("focusin", afuera);
      document.removeEventListener("keydown", tecla);
    };
  }, [abierta]);

  return (
    <header ref={barra} className={`pt-barra${abierta ? " pt-barra--abierta" : ""}`}>
      <div className="pt-ancho pt-barra__fila">
        <a className="pt-marca" href="#inicio" aria-label="Abasto, inicio" onClick={() => setAbierta(false)}>
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
          <img src="/marca/abasto-logo-horizontal-petroleo.png" alt="" width={720} height={152} />
        </a>
        <nav id="pt-nav" aria-label="Secciones">
          {SECCIONES.map((s) => (
            <a key={s.href} href={s.href} onClick={() => setAbierta(false)}>
              {s.texto}
            </a>
          ))}
        </nav>
        <div className="pt-barra__acceso">
          <Link className="pt-entrar" href="/entrar">
            Entrar
          </Link>
          <a className="pt-boton pt-ver-planes" href="#planes" onClick={() => setAbierta(false)}>
            Ver planes
          </a>
          <button
            ref={boton}
            className="pt-menu"
            type="button"
            aria-expanded={abierta}
            aria-controls="pt-nav"
            aria-label={abierta ? "Cerrar menú" : "Abrir menú"}
            onClick={() => setAbierta(!abierta)}
          >
            <span />
            <span />
          </button>
        </div>
      </div>
    </header>
  );
}
