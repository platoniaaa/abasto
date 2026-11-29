import "./EstadoVacio.css";

import Link from "next/link";
import type { ReactNode } from "react";

import { GloboAbastin } from "./abastin/GloboAbastin";

export interface PropiedadesEstadoVacio {
  /** Qué falta, en una línea: «Todavía no subes tus ventas». */
  titulo: string;
  /** Qué gana la persona al dar el paso, o quién puede darlo si ella no puede. */
  mensaje: ReactNode;
  /** El siguiente paso: uno solo. Se omite solo si la persona no puede hacer nada desde aquí. */
  accion?: { texto: string; href: string };
}

/** Un vacío es una invitación a actuar: nunca «0», «—» ni una tabla vacía. Abastín dice qué falta y hay un botón con el paso que sigue. */
export function EstadoVacio({ titulo, mensaje, accion }: PropiedadesEstadoVacio) {
  return (
    <div className="estado-vacio">
      <GloboAbastin titulo={titulo}>{mensaje}</GloboAbastin>
      {accion ? (
        <Link className="boton boton--primario estado-vacio__accion" href={accion.href}>
          {accion.texto}
        </Link>
      ) : null}
    </div>
  );
}
