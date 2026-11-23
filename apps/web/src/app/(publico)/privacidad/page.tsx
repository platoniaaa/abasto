import type { Metadata } from "next";

import { PaginaLegal } from "../../../componentes/legal/PaginaLegal";
import { PRIVACIDAD } from "../../../legal/privacidad";

export const metadata: Metadata = { title: "Política de privacidad · Abasto" };

export default function Privacidad() {
  return <PaginaLegal documento={PRIVACIDAD} />;
}
