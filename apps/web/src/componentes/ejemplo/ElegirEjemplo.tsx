"use client";

import "./ejemplo.css";

import { Cog, Hammer } from "lucide-react";
import { useState } from "react";

import { NOMBRE_RUBRO, RUBROS_DE_EJEMPLO, type RubroEjemplo } from "../../lib/ejemplo/marca";
import { BotonEjemplo } from "./BotonEjemplo";

const ICONO = { ferreteria: Hammer, repuestos: Cog };

/** Cuando no se sabe el rubro de la empresa (o no es ferretería ni repuestos): se elige cuál de los dos ejemplos mirar. */
export function ElegirEjemplo({ sugerido = "ferreteria" }: { sugerido?: RubroEjemplo }) {
  const [rubro, setRubro] = useState<RubroEjemplo>(sugerido);
  return (
    <div className="ejemplo-elegir">
      <fieldset className="ejemplo-elegir__opciones">
        <legend>¿Cuál se parece más a tu negocio?</legend>
        {RUBROS_DE_EJEMPLO.map((r) => {
          const Icono = ICONO[r];
          return (
            <label key={r} className="ejemplo-elegir__opcion">
              <input type="radio" name="rubro-ejemplo" value={r} checked={rubro === r} onChange={() => setRubro(r)} />
              <Icono size={20} strokeWidth={1.75} aria-hidden="true" />
              <span>{NOMBRE_RUBRO[r]}</span>
            </label>
          );
        })}
      </fieldset>
      {/* La `key` reinicia el botón si se cambia de rubro después de un intento fallido. */}
      <BotonEjemplo key={rubro} rubro={rubro} />
    </div>
  );
}
