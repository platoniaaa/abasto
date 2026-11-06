"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

export type Sugerencia = {
  id: string;
  codigo: string;
  descripcion: string | null;
  sucursal: string;
  proveedor: string | null;
  dd: number;
  stock_fisico: number | null;
  transito: number;
  nivel_objetivo: number;
  sugerido: number;
  costo_unitario_clp: number | null;
  es_riesgo_quiebre: boolean;
  dias_para_agotar: number | null;
  exceso: number;
  motivo_texto: string;
  explicacion: string[];
  cantidad_ajustada: number | null;
  motivo_ajuste: string | null;
  cantidad_final: number;
};

const n = (v: number, d = 0) => v.toLocaleString("es-CL", { maximumFractionDigits: d });
const clp = (v: number) => `$${Math.round(v).toLocaleString("es-CL")}`;
const sinTildes = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

const AYUDAS: [string, string, boolean][] = [
  ["Proveedor", "A quién se le compra este producto para esta sucursal.", false],
  ["Disponible", "Lo que tienes para vender hoy. Si el stock es negativo, cuenta como 0.", true],
  ["En camino", "Lo que falta por llegar de órdenes enviadas.", true],
  ["Venta diaria", "Cuánto vendes en promedio al día.", true],
  ["Cobertura", "Para cuántos días te alcanza lo que tienes.", true],
  ["Nivel objetivo", "Hasta dónde conviene llenar cuando pides.", true],
  ["Sugerido", "Lo que calcula Abasto, ya llevado a los mínimos y múltiplos del proveedor.", true],
  ["Ajuste", "Lo que cambiaste a mano, con su motivo.", true],
  ["A comprar", "Lo sugerido más tus ajustes.", true],
  ["Valor", "Lo que cuesta, sin IVA.", true],
];

export function Lista({ sugerencias, filtro }: { sugerencias: Sugerencia[]; filtro: string | undefined }) {
  const [buscar, setBuscar] = useState("");
  const [proveedor, setProveedor] = useState("");
  const [soloCompra, setSoloCompra] = useState(filtro === undefined);
  const [soloRiesgo, setSoloRiesgo] = useState(filtro === "riesgo");
  const proveedores = useMemo(() => [...new Set(sugerencias.map((s) => s.proveedor).filter((p) => p !== null))].sort(), [sugerencias]);
  const b = sinTildes(buscar.trim());
  const lista = sugerencias.filter((s) => {
    if (b) return sinTildes(`${s.codigo} ${s.descripcion ?? ""}`).includes(b);
    if (proveedor && s.proveedor !== proveedor) return false;
    if (soloCompra && s.cantidad_final <= 0) return false;
    return !soloRiesgo || s.es_riesgo_quiebre;
  });
  return (
    <>
      <form className="filtros tarjeta" role="search" aria-label="Filtros de sugerencias" onSubmit={(e) => e.preventDefault()}>
        <div className="campo">
          <label htmlFor="f-buscar">Buscar producto</label>
          <input id="f-buscar" type="search" placeholder="Código o descripción" value={buscar} onChange={(e) => setBuscar(e.target.value)} />
        </div>
        <div className="campo">
          <label htmlFor="f-prov">Proveedor</label>
          <select id="f-prov" value={proveedor} onChange={(e) => setProveedor(e.target.value)}>
            <option value="">Todos</option>
            {proveedores.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </div>
        <label className="check"><input type="checkbox" checked={soloCompra} onChange={(e) => setSoloCompra(e.target.checked)} />Solo con compra</label>
        <label className="check"><input type="checkbox" checked={soloRiesgo} onChange={(e) => setSoloRiesgo(e.target.checked)} />Solo en riesgo de quiebre</label>
      </form>
      <p><strong>{lista.length}</strong> productos</p>
      {lista.length === 0 && <div className="tarjeta"><p className="sin-margen">No hay productos con estos filtros.</p></div>}
      {lista.length > 0 && (
        <>
          <div className="tabla-cont tabla-sug">
            <table>
              <caption className="oculto-visual">Sugerencias de compra por producto</caption>
              <thead>
                <tr>
                  <th scope="col">Producto</th>
                  {AYUDAS.map(([t, a, numero]) => (
                    <th scope="col" key={t} className={numero ? "num" : undefined}>
                      <span className="ayuda-col" title={a}>{t}</span>
                    </th>
                  ))}
                  <th scope="col">Motivo</th>
                </tr>
              </thead>
              <tbody>
                {lista.map((s) => (
                  <tr key={s.id}>
                    <td className="prod">
                      <Link href={`/sugerencias/${s.id}`}>{s.descripcion ?? s.codigo}</Link>
                      <div className="cod">{s.codigo}</div>
                      {s.es_riesgo_quiebre && <span className="chip rojo">Riesgo de quiebre</span>}
                    </td>
                    <td>{s.proveedor ?? "Sin proveedor"}</td>
                    <td className="num">{n(Math.max(0, s.stock_fisico ?? 0))} u{(s.stock_fisico ?? 0) < 0 && <div className="sec">físico {n(s.stock_fisico ?? 0)} u</div>}</td>
                    <td className="num">{n(s.transito)} u</td>
                    <td className="num">{s.dd > 0 ? n(s.dd, 2) : "—"}</td>
                    <td className="num">{s.dias_para_agotar === null ? "—" : `${n(s.dias_para_agotar, 1)} d`}</td>
                    <td className="num">{n(s.nivel_objetivo)} u</td>
                    <td className="num">{n(s.sugerido)} u</td>
                    <td className="num">{s.cantidad_ajustada === null ? "—" : <>{n(s.cantidad_ajustada - s.sugerido)} u<div className="sec">{s.motivo_ajuste}</div></>}</td>
                    <td className="num"><strong>{n(s.cantidad_final)} u</strong></td>
                    <td className="num">{s.cantidad_final > 0 ? clp(s.cantidad_final * (s.costo_unitario_clp ?? 0)) : "—"}</td>
                    <td className="pol">{s.motivo_texto}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="tarjetas-movil">
            {lista.map((s) => (
              <article className="tarjeta" key={s.id}>
                <Link href={`/sugerencias/${s.id}`}><strong>{s.descripcion ?? s.codigo}</strong></Link>
                <div className="cod">{s.codigo} · {s.proveedor ?? "Sin proveedor"}</div>
                <div className="fila-dato"><span>A comprar</span><strong>{n(s.cantidad_final)} u</strong></div>
                <div className="fila-dato"><span>Valor</span><span>{s.cantidad_final > 0 ? clp(s.cantidad_final * (s.costo_unitario_clp ?? 0)) : "—"}</span></div>
                <div className="fila-dato"><span>Disponible</span><span>{n(Math.max(0, s.stock_fisico ?? 0))} u</span></div>
              </article>
            ))}
          </div>
        </>
      )}
      <p className="sec mt">Venta diaria en u por día. Cobertura en días (d). Todos los montos sin IVA.</p>
    </>
  );
}
