import "./CargandoAbastin.css";

import { Abastin } from "./Abastin";

export interface PropiedadesCargandoAbastin {
  /** Lo que Abastín está haciendo, en una frase: «Calculando tus compras». Los puntos los pone la pieza. */
  texto: string;
}

/** Los puntos suspensivos que traiga el texto sobran: la pieza ya dibuja los suyos, y un lector de pantalla no los necesita. */
const sinPuntos = (texto: string) => texto.trim().replace(/[\s.\u2026]+$/u, "");

/** Un estado de carga con la voz de Abastín. Se anuncia como estado (`role="status"`). */
export function CargandoAbastin({ texto }: PropiedadesCargandoAbastin) {
  const frase = sinPuntos(texto);
  // Los puntos viajan pegados a la última palabra: si el texto baja de línea, nunca quedan solos en la siguiente.
  const corte = frase.lastIndexOf(" ") + 1;
  return (
    <div className="cargando-abastin" role="status">
      <Abastin tamano="s" alt="" />
      <span className="cargando-abastin__texto">
        {frase.slice(0, corte)}
        <span className="cargando-abastin__fin">
          {frase.slice(corte)}
          <span className="cargando-abastin__puntos" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
        </span>
      </span>
    </div>
  );
}
