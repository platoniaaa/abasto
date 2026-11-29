import type { Metadata } from "next";

import { PaginaLegal } from "../../../componentes/legal/PaginaLegal";
import { SUBENCARGADOS_DOCUMENTO } from "../../../legal/subencargados";

export const metadata: Metadata = { title: "Subencargados" };

export default function Subencargados() {
  return <PaginaLegal documento={SUBENCARGADOS_DOCUMENTO} />;
}
