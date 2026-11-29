import "./Etiqueta.css";

import type { ReactNode } from "react";

export type TonoEtiqueta = "ambar" | "petroleo" | "neutra";

export type TamanoEtiqueta = "normal" | "grande";

export interface PropiedadesEtiqueta {
  tono?: TonoEtiqueta;
  /** `grande` es para cuando la etiqueta hace de título de lo destacado (el nombre del plan gratis en la portada). */
  tamano?: TamanoEtiqueta;
  children: ReactNode;
}

/**
 * La etiqueta de góndola: marca lo que importa («Gratis para siempre», «Ejemplo», un contador). Máximo dos por pantalla: si
 * todo lleva etiqueta, ninguna destaca.
 */
export function Etiqueta({ tono = "ambar", tamano = "normal", children }: PropiedadesEtiqueta) {
  const clases = tamano === "grande" ? `etiqueta etiqueta--${tono} etiqueta--grande` : `etiqueta etiqueta--${tono}`;
  return <span className={clases}>{children}</span>;
}
