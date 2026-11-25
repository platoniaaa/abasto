import { fechaLarga } from "../../legal/modelo";
import { HUELLAS, type TextoDeVersion } from "../../legal/versiones";
import { Aviso } from "../Aviso";
import { Bloque } from "./PaginaLegal";

/** Una versión anterior de los textos legales, completa y con su huella (01 RF-PLAT-007). */
export function PaginaVersion({ texto }: { texto: TextoDeVersion }) {
  return (
    <article className="legal">
      <h1>Textos legales anteriores</h1>
      <p className="legal__vigencia">{`Versión ${texto.version} · Vigente desde el ${fechaLarga(texto.vigente_desde)}`}</p>
      <Aviso variante="atencion">Hay una versión más nueva publicada. Esta se conserva para saber qué texto se aceptó.</Aviso>
      <p>Huella SHA-256 del texto: {HUELLAS[texto.version]}</p>
      <p>{texto.aviso}</p>
      {Object.entries(texto.documentos).map(([clave, documento]) => (
        <section key={clave}>
          <h2>{documento.titulo}</h2>
          <p>{documento.introduccion}</p>
          {documento.secciones.map((seccion) => (
            <section key={seccion.id}>
              <h3>{seccion.titulo}</h3>
              {seccion.bloques.map((bloque, indice) => (
                <Bloque key={indice} bloque={bloque} />
              ))}
            </section>
          ))}
        </section>
      ))}
    </article>
  );
}
