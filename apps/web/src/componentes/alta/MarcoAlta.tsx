import "./MarcoAlta.css";

import type { ReactNode } from "react";

import { PanelBeneficios } from "./PanelBeneficios";
import { type PasoAlta, PasosAlta } from "./PasosAlta";

export interface PropiedadesMarcoAlta {
  paso: PasoAlta;
  /** Lo que va en el panel de la derecha. Sin esta propiedad, `<PanelBeneficios />`; con `null`, el marco queda sin panel. */
  panel?: ReactNode;
  children: ReactNode;
}

/**
 * El marco de las pantallas del alta: a la izquierda los pasos y el contenido; a la derecha, un panel petróleo-noche con Abastín.
 * En 860 px o menos el panel pasa arriba y queda compacto (Abastín y una frase), para que el formulario se vea de inmediato.
 * En un panel propio, lo que no deba verse en celular lleva la clase `marco-alta__extra`. En el código el contenido va antes
 * que el panel (el formulario es lo primero que se lee y se recorre con el teclado); por eso en el panel compacto no debe quedar
 * nada que reciba el foco: los enlaces y botones de un panel propio también llevan `marco-alta__extra`.
 */
export function MarcoAlta({ paso, panel, children }: PropiedadesMarcoAlta) {
  const contenidoPanel = panel === undefined ? <PanelBeneficios /> : panel;
  const conPanel = contenidoPanel !== null && contenidoPanel !== false;
  return (
    <div className="marco-alta" data-panel={conPanel ? "si" : "no"}>
      <div className="marco-alta__contenido">
        <PasosAlta actual={paso} />
        {children}
      </div>
      {conPanel ? (
        <aside className="marco-alta__panel" aria-label="Abastín, tu comprador digital">
          {contenidoPanel}
        </aside>
      ) : null}
    </div>
  );
}
