import "../maqueta.css";

import type { ReactNode } from "react";

import { MarcoAcceso } from "../../componentes/armazon/MarcoAcceso";

/** Las pantallas de entrada: el marco simple (fondo, logo y pie legal) con la hoja angosta o, con `MarcoAlta`, a todo el ancho. */
export default function LayoutAcceso({ children }: { children: ReactNode }) {
  return <MarcoAcceso>{children}</MarcoAcceso>;
}
