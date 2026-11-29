import "./GloboAbastin.css";

import type { ReactNode } from "react";

import { Abastin } from "./Abastin";

export interface PropiedadesGloboAbastin {
  /** La línea fuerte del globo: el saludo o el dato que importa. */
  titulo?: string;
  children: ReactNode;
}

/**
 * Abastín habla: su avatar y un globo con lo que dice. Es la voz del producto en los momentos de guía, de vacío y de carga;
 * no se usa de adorno. Abasto calcula y Abastín conversa: los números que diga vienen del cálculo, nunca se inventan aquí.
 */
export function GloboAbastin({ titulo, children }: PropiedadesGloboAbastin) {
  return (
    <div className="globo-abastin">
      <Abastin tamano="m" />
      <div className="globo-abastin__globo">
        {titulo ? <p className="globo-abastin__titulo">{titulo}</p> : null}
        <div className="globo-abastin__texto">{children}</div>
      </div>
    </div>
  );
}
