import "./Etiqueta.css";

import type { ReactNode } from "react";

export type TonoEtiqueta = "ambar" | "petroleo" | "neutra";

export interface PropiedadesEtiqueta {
  tono?: TonoEtiqueta;
  children: ReactNode;
}

/**
 * La etiqueta de góndola: marca lo que importa («Gratis para siempre», «Ejemplo», un contador). Máximo dos por pantalla: si
 * todo lleva etiqueta, ninguna destaca.
 */
export function Etiqueta({ tono = "ambar", children }: PropiedadesEtiqueta) {
  return <span className={`etiqueta etiqueta--${tono}`}>{children}</span>;
}
