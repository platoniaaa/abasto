"use client";

import { useState } from "react";

import { type CambioDePlan, plan } from "../../lib/plataforma";

const pesos = (n: number) => `$${Math.round(n).toLocaleString("es-CL")}`;

/** El precio mensual que se escribe y, antes de guardar, lo que se va a cobrar: en un contrato anual, los 12 meses. Sin UF a pesos ni IVA.
 * Con `cambio`, también el descuento por los días sin usar del plan que canceló: viene el sugerido y el fundador lo puede cambiar. */
export function PrecioAcordado({ id, anual, inicial, cambio }: { id: string; anual: boolean; inicial?: number | null; cambio?: CambioDePlan | null }) {
  const [precio, setPrecio] = useState(inicial == null ? "" : String(inicial));
  const numero = Number(precio);
  const valido = precio !== "" && Number.isFinite(numero) && numero >= 0;
  const total = valido ? numero * (anual ? 12 : 1) : null;
  const sugerido = cambio?.credito_clp ?? null;
  // Mientras no lo cambie, el descuento es el sugerido, sin pasar del primer pago.
  const [escrito, setEscrito] = useState<string | null>(null);
  const descuento = escrito ?? (sugerido === null ? "" : String(total === null ? sugerido : Math.min(sugerido, total)));
  const queda = total !== null && descuento !== "" ? total - Number(descuento) : null;
  const precioMensual = (
    <div className="campo">
      <label htmlFor={id}>Precio mensual acordado (CLP sin IVA{anual ? "; se cobran 12 meses" : ""})</label>
      <input id={id} name="precio_acordado_clp" type="number" min={0} step={1} required value={precio} onChange={(e) => setPrecio(e.target.value)} />
      <p className="sec" role="status">
        {valido && (anual ? `Total anual: ${pesos(numero * 12)} + IVA (12 meses de ${pesos(numero)}).` : `Se cobran ${pesos(numero)} + IVA al mes.`)}
      </p>
    </div>
  );
  if (!cambio || cambio.dias === 0) return precioMensual;
  return (
    <>
      {precioMensual}
      <div className="campo">
        <label htmlFor={`${id}-d`}>
          Descuento por los {cambio.dias} días de {plan(cambio.plan_actual)} sin usar (CLP sin IVA)
        </label>
        <input id={`${id}-d`} name="descuento_dias_clp" type="number" min={0} max={total ?? undefined} step={1} required value={descuento} onChange={(e) => setEscrito(e.target.value)} />
        <p className="sec" role="status">
          {sugerido !== null && `Sugerido: ${pesos(sugerido)}. `}
          {queda !== null && queda >= 0 && `Primer pago: ${pesos(queda)} + IVA. `}
          {queda !== null && queda < 0 && "El descuento no puede ser mayor que el primer pago. "}
          {total !== null && sugerido !== null && sugerido > total && descuento !== "" && Number(descuento) === total && `No cabe entero en el primer pago: quedan ${pesos(sugerido - total)} a favor del cliente. Acuérdalo con él, porque Abasto no los descuenta solo.`}
        </p>
        {cambio.avisos.map((a) => (
          <p key={a} className="sec">
            {a}
          </p>
        ))}
      </div>
    </>
  );
}
