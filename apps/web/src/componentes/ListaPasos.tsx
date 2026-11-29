import "./ListaPasos.css";

import { Check } from "lucide-react";
import Link from "next/link";
import { useId } from "react";

export interface PasoDeLista {
  /** El paso en palabras de quien lo hace: «Sube tus ventas». */
  titulo: string;
  /** Por qué importa o qué necesita, en una línea. */
  detalle?: string;
  hecho: boolean;
  /** Adónde ir para hacerlo (o para revisarlo, si ya está hecho). */
  accion?: { texto: string; href: string };
}

export interface PropiedadesListaPasos {
  pasos: PasoDeLista[];
  /** El nombre de la lista. */
  titulo?: string;
}

type Estado = "hecho" | "siguiente" | "pendiente";

/**
 * La lista «Deja lista tu empresa»: cuántos pasos van («2 de 5») y cuál sigue. El primer paso sin hacer es el siguiente: es el
 * único con botón; los demás llevan un enlace tranquilo. Sin pasos no pinta nada.
 */
export function ListaPasos({ pasos, titulo = "Deja lista tu empresa" }: PropiedadesListaPasos) {
  const id = useId();
  if (pasos.length === 0) return null;
  const hechos = pasos.filter((p) => p.hecho).length;
  const siguiente = pasos.findIndex((p) => !p.hecho);
  return (
    <section className="lista-pasos" aria-labelledby={id}>
      <div className="lista-pasos__cabeza">
        <h2 className="lista-pasos__titulo" id={id}>
          {titulo}
        </h2>
        <p className="lista-pasos__avance">
          {hechos} de {pasos.length}
          <span className="oculto-visual"> pasos hechos</span>
        </p>
      </div>
      <div className="lista-pasos__barra" aria-hidden="true">
        {pasos.map((_, i) => (
          <span key={i} className={i < hechos ? "lista-pasos__tramo lista-pasos__tramo--lleno" : "lista-pasos__tramo"} />
        ))}
      </div>
      <ol className="lista-pasos__lista">
        {pasos.map((paso, i) => {
          const estado: Estado = paso.hecho ? "hecho" : i === siguiente ? "siguiente" : "pendiente";
          return (
            <li key={i} className={`lista-pasos__paso lista-pasos__paso--${estado}`} aria-current={estado === "siguiente" ? "step" : undefined}>
              <span className="lista-pasos__marca" aria-hidden="true">
                {paso.hecho ? <Check size={20} strokeWidth={1.75} /> : i + 1}
              </span>
              <div className="lista-pasos__texto">
                <p className="lista-pasos__nombre">
                  {paso.titulo}
                  {paso.hecho ? <span className="oculto-visual"> (hecho)</span> : null}
                </p>
                {paso.detalle ? <p className="lista-pasos__detalle">{paso.detalle}</p> : null}
              </div>
              {paso.accion ? (
                <Link className={estado === "siguiente" ? "boton boton--primario lista-pasos__accion" : "lista-pasos__accion lista-pasos__enlace"} href={paso.accion.href}>
                  {paso.accion.texto}
                </Link>
              ) : null}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
