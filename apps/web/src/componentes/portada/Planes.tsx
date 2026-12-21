"use client";

import Link from "next/link";
import { useState } from "react";

import type { PlanPortada } from "./planesPortada";

/** Los tres planes. En escritorio se ven completos; en celular, el precio y el botón siempre a la vista y «+» abre el detalle. */
export function Planes({ planes }: { planes: readonly PlanPortada[] }) {
  const [abierto, setAbierto] = useState<string | null>(null);
  return (
    <div className="pt-planes__grilla">
      {planes.map((p) => {
        const ver = abierto === p.nombre;
        const id = `pt-incluye-${p.nombre.toLowerCase()}`;
        return (
          <div key={p.nombre} className={`pt-plan${ver ? " pt-plan--abierto" : ""}`}>
            <div className="pt-plan__cabeza">
              <h3>{p.nombre}</h3>
              <p className="pt-plan__precio">
                {p.precio}
                {p.periodo && <small> {p.periodo}</small>}
              </p>
              <p className="pt-plan__condicion">
                {p.condiciones.map((c) => (
                  <span key={c}>{c}</span>
                ))}
              </p>
              <button
                className="pt-plan__mas"
                type="button"
                aria-expanded={ver}
                aria-controls={id}
                aria-label={`Qué incluye ${p.nombre}`}
                onClick={() => setAbierto(ver ? null : p.nombre)}
              >
                <span className="pt-mas" aria-hidden="true" />
              </button>
            </div>
            <Link className={`pt-boton pt-plan__boton${p.destacado ? "" : " pt-boton--borde"}`} href={p.accion.href}>
              {p.accion.texto}
            </Link>
            <div className="pt-plan__cuerpo" id={id}>
              <p>{p.para}</p>
              <ul>
                {p.incluye.map((i) => (
                  <li key={i}>{i}</li>
                ))}
              </ul>
            </div>
          </div>
        );
      })}
    </div>
  );
}
