import "./PanelBeneficios.css";

import { Lock, ShoppingCart, Tag } from "lucide-react";

import { GloboAbastin } from "../abastin/GloboAbastin";
import { type RubroEjemplo, TarjetaEjemplo } from "./TarjetaEjemplo";

const BENEFICIOS = [
  { icono: ShoppingCart, texto: "Ves qué comprar esta semana" },
  { icono: Tag, texto: "Gratis para siempre, sin tarjeta" },
  { icono: Lock, texto: "Tus datos son solo de tu empresa" },
] as const;

export interface PropiedadesPanelBeneficios {
  /** El rubro del ejemplo; ferretería si no se sabe todavía. */
  rubro?: RubroEjemplo;
  /** Lo que dice Abastín bajo su saludo. En celular es lo único del panel que se ve, así que tiene que entenderse solo. */
  saludo?: string;
}

/**
 * El contenido por defecto del panel del alta: Abastín saluda, muestra un ejemplo de lo que la persona va a ver y deja tres
 * razones para seguir. Va sobre el panel petróleo-noche de `MarcoAlta`; en celular quedan solo Abastín y su frase.
 */
export function PanelBeneficios({ rubro = "ferreteria", saludo = "Tu comprador digital: te digo qué comprar, cuánto y cuándo." }: PropiedadesPanelBeneficios) {
  return (
    <div className="panel-beneficios">
      <GloboAbastin titulo="Hola, soy Abastín">{saludo}</GloboAbastin>
      <div className="panel-beneficios__ejemplo marco-alta__extra">
        <TarjetaEjemplo rubro={rubro} />
      </div>
      <ul className="panel-beneficios__lista marco-alta__extra">
        {BENEFICIOS.map(({ icono: Icono, texto }) => (
          <li key={texto} className="panel-beneficios__beneficio">
            <Icono size={24} strokeWidth={1.75} aria-hidden="true" />
            <span>{texto}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
