"use client";

import { useEffect, useRef, useState } from "react";

import { cantidad, PEDIDO, pesos, type ProductoPedido, total } from "./ejemplo";

const SUGERIDAS: readonly number[] = PEDIDO.map((p) => p.sugerido);

/** La orden de ejemplo: se ajusta y se aprueba en el navegador. No crea órdenes ni envía nada. */
export function OrdenEjemplo() {
  const [cantidades, setCantidades] = useState(SUGERIDAS);
  const [elegido, setElegido] = useState(0);
  const [aprobada, setAprobada] = useState(false);
  const tarjeta = useRef<HTMLDivElement>(null);
  const tocada = useRef(false);
  const barra = useRef<HTMLInputElement>(null);
  const producto = useRef<HTMLSelectElement>(null);

  const suma = total(cantidades);
  const actual = PEDIDO[elegido] as ProductoPedido;
  const pide = cantidades[elegido] ?? 0;
  const tope = actual.sugerido * 2;

  // El avance pintado de la barra va por CSSOM: la política de seguridad no admite el atributo `style`.
  useEffect(() => {
    barra.current?.style.setProperty("--avance", `${(100 * pide) / tope}%`);
  }, [pide, tope, aprobada]);

  // Después de pintar: al aprobar, la tarjeta pierde el panel de ajuste y cambia de alto.
  useEffect(() => {
    if (tocada.current) tarjeta.current?.scrollIntoView({ block: "nearest" });
  }, [aprobada]);

  function volver() {
    setCantidades(SUGERIDAS);
    setElegido(0);
  }

  function aprobar() {
    if (aprobada) volver();
    tocada.current = true;
    setAprobada(!aprobada);
  }

  return (
    <div ref={tarjeta} className={`pt-orden${aprobada ? " pt-orden--aprobada" : ""}`} role="group" aria-labelledby="pt-orden">
      <div className="pt-orden__cabeza">
        <h3 id="pt-orden">Orden de compra</h3>
        <span className="pt-orden__marca">{aprobada ? "Aprobada" : "Ejemplo"}</span>
      </div>
      <ul className="pt-orden__lista">
        {PEDIDO.map((p, i) => {
          const n = cantidades[i] ?? 0;
          return (
            <li key={p.nombre}>
              <div>
                <strong>{p.nombre}</strong>
                <span>{n ? `${cantidad(n, p)} × ${pesos(p.precio)}` : "Fuera del pedido"}</span>
              </div>
              <strong>{pesos(n * p.precio)}</strong>
            </li>
          );
        })}
      </ul>
      <div className="pt-orden__total">
        <span>
          Total sin IVA <small>CLP</small>
        </span>
        <strong aria-live="polite" aria-atomic="true">
          {pesos(suma)}
        </strong>
      </div>
      {!aprobada && (
        <details className="pt-ajuste">
          <summary>
            Ajustar cantidades
            <span className="pt-mas" aria-hidden="true" />
          </summary>
          <div className="pt-ajuste__controles">
            <label className="pt-oculto" htmlFor="pt-producto">
              Producto de ejemplo
            </label>
            <select ref={producto} id="pt-producto" value={elegido} onChange={(e) => setElegido(Number(e.target.value))}>
              {PEDIDO.map((p, i) => (
                <option key={p.nombre} value={i}>
                  {p.nombre}
                </option>
              ))}
            </select>
            <div className="pt-ajuste__rotulo">
              <label htmlFor="pt-cantidad">Cantidad a pedir</label>
              <strong className="pt-ajuste__nivel">{cantidad(pide, actual)}</strong>
            </div>
            <input
              ref={barra}
              className="pt-ajuste__barra"
              type="range"
              id="pt-cantidad"
              min={0}
              max={tope}
              value={pide}
              aria-valuetext={cantidad(pide, actual)}
              aria-describedby="pt-sugerida"
              onChange={(e) => {
                const n = Number(e.target.value);
                setCantidades(cantidades.map((c, i) => (i === elegido ? n : c)));
              }}
            />
            <p className="pt-ajuste__nota" id="pt-sugerida">
              Abasto sugirió {cantidad(actual.sugerido, actual)}.
            </p>
            {cantidades.some((c, i) => c !== SUGERIDAS[i]) && (
              <button
                className="pt-ajuste__volver"
                type="button"
                onClick={() => {
                  volver();
                  producto.current?.focus({ preventScroll: true });
                }}
              >
                Volver a las cantidades sugeridas
              </button>
            )}
          </div>
        </details>
      )}
      <button className="pt-boton pt-orden__aprobar" type="button" disabled={!suma} onClick={aprobar}>
        {aprobada ? "Volver a probar" : "Aprobar pedido de ejemplo"}
      </button>
      <p className="pt-orden__aviso" role="status">
        {aprobada ? "Aprobaste el ejemplo. No se envió al proveedor." : suma ? "Simulación sin envío al proveedor." : "Agrega al menos un producto para aprobar."}
      </p>
    </div>
  );
}
