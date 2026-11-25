"use client";

import { useState } from "react";

const pesos = (n: number) => `$${Math.round(n).toLocaleString("es-CL")}`;

/** El precio mensual que se escribe y, antes de guardar, lo que se va a cobrar: en un contrato anual, los 12 meses. Sin UF a pesos ni IVA. */
export function PrecioAcordado({ id, anual, inicial }: { id: string; anual: boolean; inicial?: number | null }) {
  const [precio, setPrecio] = useState(inicial == null ? "" : String(inicial));
  const numero = Number(precio);
  const valido = precio !== "" && Number.isFinite(numero) && numero >= 0;
  return (
    <div className="campo">
      <label htmlFor={id}>Precio mensual acordado (CLP sin IVA{anual ? "; se cobran 12 meses" : ""})</label>
      <input id={id} name="precio_acordado_clp" type="number" min={0} step={1} required value={precio} onChange={(e) => setPrecio(e.target.value)} />
      <p className="sec" role="status">
        {valido && (anual ? `Total anual: ${pesos(numero * 12)} + IVA (12 meses de ${pesos(numero)}).` : `Se cobran ${pesos(numero)} + IVA al mes.`)}
      </p>
    </div>
  );
}
