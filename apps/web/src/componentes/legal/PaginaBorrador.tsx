import { AVISO_BORRADOR, MARCA_BORRADOR } from "../../legal/borradores";
import type { DocumentoLegal } from "../../legal/modelo";
import { Aviso } from "../Aviso";
import { Bloque } from "./PaginaLegal";

/** Un borrador legal para clientes reales (B10): marcado en el título, al inicio y al final como «BORRADOR — revisar con abogado». */
export function PaginaBorrador({ documento }: { documento: DocumentoLegal }) {
  return (
    <article className="legal legal--borrador">
      <p className="legal__marca-borrador">
        <strong>{MARCA_BORRADOR}</strong>
      </p>
      <h1>{`${documento.titulo} (${MARCA_BORRADOR})`}</h1>
      <Aviso variante="atencion" titulo={MARCA_BORRADOR}>
        {AVISO_BORRADOR}
      </Aviso>
      <p>{documento.introduccion}</p>
      {documento.secciones.map((seccion) => (
        <section key={seccion.id} id={seccion.id} aria-labelledby={`${seccion.id}-titulo`}>
          <h2 id={`${seccion.id}-titulo`}>{seccion.titulo}</h2>
          {seccion.bloques.map((bloque, indice) => (
            <Bloque key={indice} bloque={bloque} />
          ))}
        </section>
      ))}
      <p className="legal__marca-borrador">
        <strong>{MARCA_BORRADOR}</strong>
      </p>
    </article>
  );
}
