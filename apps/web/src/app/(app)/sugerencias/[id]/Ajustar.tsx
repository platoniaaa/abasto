"use client";

import { useRef } from "react";

import { ajustar } from "../../acciones";

const MOTIVOS = [
  "Promoción o liquidación propia",
  "Pedido de un cliente, obra o licitación",
  "Alza de precio anunciada u oferta del proveedor",
  "Temporada que el cálculo no ve",
  "Mínimo de exhibición",
  "Desconfío del stock o de la venta cargada",
  "Tengo stock o mercadería por llegar que Abasto no ve",
  "Espero vender menos",
  "Falta de caja",
  "Otro",
];

export function Ajustar({ id, nombre, cantidad, resumen }: { id: string; nombre: string; cantidad: number; resumen: string }) {
  const dialogo = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button className="btn" type="button" onClick={() => dialogo.current?.showModal()}>
        Ajustar
      </button>
      <dialog ref={dialogo} aria-labelledby="dialogo-titulo">
        <form action={ajustar.bind(null, id)}>
          <div className="cab"><h2 id="dialogo-titulo">Ajustar {nombre}</h2></div>
          <div className="cuerpo form-col">
            <p className="sec sin-margen">{resumen}</p>
            <div className="campo">
              <label htmlFor="cantidad">Cantidad a comprar</label>
              <input id="cantidad" name="cantidad" type="number" min={0} step={1} defaultValue={cantidad} required />
            </div>
            <div className="campo">
              <label htmlFor="motivo">Motivo</label>
              <select id="motivo" name="motivo" required defaultValue="">
                <option value="" disabled>Elige un motivo</option>
                {MOTIVOS.map((m) => <option key={m}>{m}</option>)}
              </select>
            </div>
          </div>
          <div className="pie-d">
            <button className="btn sec2" type="button" onClick={() => dialogo.current?.close()}>Cancelar</button>
            <button className="btn" type="submit">Guardar ajuste</button>
          </div>
        </form>
      </dialog>
    </>
  );
}
