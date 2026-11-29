import "./PasosAlta.css";

import { Check } from "lucide-react";

export type PasoAlta = 1 | 2 | 3;

/** Los tres pasos del alta, en orden. Es una secuencia de verdad: por eso van numerados. */
export const ROTULOS_ALTA = ["Cuenta", "Tu negocio", "Listo"] as const;

export interface PropiedadesPasosAlta {
  actual: PasoAlta;
}

/** Dónde va la persona en el alta: los pasos hechos llevan un visto, el actual se resalta y los que faltan esperan. */
export function PasosAlta({ actual }: PropiedadesPasosAlta) {
  return (
    <ol className="pasos-alta" aria-label="Pasos para empezar">
      {ROTULOS_ALTA.map((rotulo, i) => {
        const numero = i + 1;
        const estado = numero < actual ? "hecho" : numero === actual ? "actual" : "pendiente";
        return (
          <li key={rotulo} className={`pasos-alta__paso pasos-alta__paso--${estado}`} aria-current={estado === "actual" ? "step" : undefined}>
            <span className="pasos-alta__ficha">
              <span className="pasos-alta__marca" aria-hidden="true">
                {estado === "hecho" ? <Check size={20} strokeWidth={1.75} /> : numero}
              </span>
              <span className="pasos-alta__rotulo">
                {rotulo}
                {estado === "hecho" ? <span className="oculto-visual"> (hecho)</span> : null}
              </span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}
