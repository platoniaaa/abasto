import Link from "next/link";
import { Fragment } from "react";

import { AVISO_TEXTO_DE_PRUEBA, type BloqueLegal, type DocumentoLegal, FECHA_VIGENCIA, fechaLarga, VERSION_LEGAL } from "../../legal/modelo";
import { VERSIONES_ANTERIORES } from "../../legal/versiones";
import { Aviso } from "../Aviso";
import { Tabla } from "../Tabla";

export function Bloque({ bloque }: { bloque: BloqueLegal }) {
  if (bloque.tipo === "parrafo") return <p>{bloque.texto}</p>;
  if (bloque.tipo === "lista") {
    return (
      <ul>
        {bloque.items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    );
  }
  return (
    <Tabla
      titulo={bloque.titulo}
      columnas={bloque.columnas.map((titulo, indice) => ({ clave: titulo, titulo, celda: (fila: readonly string[]) => fila[indice] }))}
      filas={bloque.filas}
      clave={(fila) => fila.join("|")}
      vacio="Sin datos."
    />
  );
}

/** Una página legal pública: título, versión y vigencia, la nota de texto de prueba y las secciones del documento. */
export function PaginaLegal({ documento }: { documento: DocumentoLegal }) {
  return (
    <article className="legal">
      <h1>{documento.titulo}</h1>
      <p className="legal__vigencia">{`Versión ${VERSION_LEGAL} · Vigente desde el ${fechaLarga(FECHA_VIGENCIA)}`}</p>
      <Aviso variante="info">{AVISO_TEXTO_DE_PRUEBA}</Aviso>
      <p>{documento.introduccion}</p>
      {documento.secciones.map((seccion) => (
        <section key={seccion.id} id={seccion.id} aria-labelledby={`${seccion.id}-titulo`}>
          <h2 id={`${seccion.id}-titulo`}>{seccion.titulo}</h2>
          {seccion.bloques.map((bloque, indice) => (
            <Bloque key={indice} bloque={bloque} />
          ))}
        </section>
      ))}
      <p>
        Versiones anteriores:{" "}
        {VERSIONES_ANTERIORES.map((version, indice) => (
          <Fragment key={version}>
            {indice > 0 && ", "}
            <Link href={`/versiones-legales/${version}`}>{`versión ${version}`}</Link>
          </Fragment>
        ))}
        .
      </p>
    </article>
  );
}
