import type { Metadata } from "next";

import { PaginaLegal } from "../../../componentes/legal/PaginaLegal";
import { TERMINOS } from "../../../legal/terminos";

export const metadata: Metadata = { title: "Términos de servicio" };

export default function Terminos() {
  return <PaginaLegal documento={TERMINOS} />;
}
