import type { ReactNode } from "react";

import { Marca } from "../../componentes/armazon/Marca";

/** Las páginas públicas: salto al contenido, la marca y un único `<main>`. No leen la sesión. */
export default function LayoutPublico({ children }: { children: ReactNode }) {
  return (
    <>
      <a className="saltar" href="#contenido">
        Saltar al contenido
      </a>
      <header className="cabecera-publica">
        <Marca href="/" clara />
      </header>
      <main id="contenido" tabIndex={-1} className="contenido contenido--angosto">
        {children}
      </main>
    </>
  );
}
