"use client";

import "./sugerencias.css";

import Link from "next/link";
import { useMemo, useState } from "react";

import { armarOrdenes } from "../acciones";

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
  modo?: string | null;
  clase_frecuencia?: string | null;
  clase_valor?: string | null;
  csl_objetivo?: number | null;
  quiebres_esperados_anio?: number | null;
  semaforo?: string | null;
  es_referencial?: boolean;
  plazo_dias_habiles?: number | null;
  sugerido_unidades_compra?: number | null;
  unidad_compra?: string | null;
  banda_historia?: BandaHistoria | null;
  historia_meses?: number | null;
  tope_aplicado?: "mes_mayor" | "cobertura" | null;
  tope_unidades?: number | null;
  cantidad_minima_posible?: number | null;
  banderas?: string[];
  producto_id?: string | null;
  /** El modelo lo eligió la persona en el selector o en sus reglas (confianza T4). */
  modelo_elegido_por_ti?: boolean;
  /** La marca «No reponer» que rige en la sucursal (bloque 4). */
  no_reponer?: { motivo: string; desde: string | null; sucursal_id: string | null } | null;
};

export type BandaHistoria = "sin_datos" | "rojo" | "amarillo" | "verde";
/** La etiqueta por historia de ventas (confianza T1); en verde y en corridas viejas (nula) no se muestra nada. Va con el tono
 * neutro (crema): los colores del semáforo son solo para el estado del stock. */
export const ETIQUETA_BANDA: Partial<Record<BandaHistoria, [string, string]>> = {
  sin_datos: ["Sin datos", "gris"],
  rojo: ["Provisional", "gris"],
  amarillo: ["Sin temporada", "gris"],
};
/** Cuando todas las filas llevan la misma etiqueta, va una sola vez bajo la tabla y no en cada fila. */
export const NOTA_BANDA: Partial<Record<BandaHistoria, string>> = {
  sin_datos: "Sin datos: todavía no tengo ventas de estos productos, así que la sugerencia es solo una referencia.",
  rojo: "Provisional: con pocas ventas, la sugerencia es una referencia. Revísala antes de pedir.",
  amarillo: "Sin temporada: con menos de un año de ventas no ajusto por temporada.",
};
export const LEYENDA_APROBACION = "Abasto sugiere, tú decides: nada se pide sin tu aprobación.";
export const TEXTO_PROVISIONAL = "Entiendo que es provisional";

const n = (v: number, d = 0) => v.toLocaleString("es-CL", { maximumFractionDigits: d });
const clp = (v: number) => `$${Math.round(v).toLocaleString("es-CL")}`;
const sinTildes = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

// El semáforo de cada fila, con las mismas reglas que las tarjetas del resumen (RF-SUG-002): riesgo de quiebre, sobrestock o en rango.
export type Semaforo = "riesgo" | "sobrestock" | "en_rango";
export const semaforoDe = (s: Sugerencia): Semaforo => (s.es_riesgo_quiebre ? "riesgo" : s.exceso > 0 ? "sobrestock" : "en_rango");
const TEXTO_SEMAFORO: Record<Semaforo, string> = { riesgo: "Riesgo de quiebre", sobrestock: "Sobrestock", en_rango: "En rango" };
const COLOR_SEMAFORO: Record<Semaforo, string> = { riesgo: "rojo", sobrestock: "amarillo", en_rango: "verde" };
const conCompra = (s: Sugerencia) => s.cantidad_final > 0 && s.proveedor !== null;
/** Una sugerencia referencial entra a la orden solo si la persona marcó «Entiendo que es provisional». */
export const ordenable = (s: Sugerencia, entendidas: ReadonlySet<string>) => conCompra(s) && (!s.es_referencial || entendidas.has(s.id));

/** Las columnas van agrupadas de a pares para que la tabla quepa sin desplazarse desde 861 px: lo que tienes con lo que viene,
 * la cobertura con la venta diaria y lo que compras con lo que sugirió Abasto y tu ajuste. */
const AYUDAS: [string, string, boolean, string?][] = [
  ["Tienes", "Lo que tienes para vender hoy (si el stock es negativo, cuenta como 0) y, debajo, lo que viene en camino de órdenes enviadas.", true],
  ["Te alcanza", "Para cuántos días te alcanza lo que tienes y, debajo, cuánto vendes en promedio al día.", true],
  ["Lo que conviene tener", "Hasta dónde conviene llenar cuando pides.", true, "sug-col-nivel"],
  ["A comprar", "Lo que calcula Abasto, ya llevado a los mínimos y múltiplos del proveedor, más lo que cambiaste a mano.", true],
  ["Valor", "Lo que cuesta, sin IVA.", true],
];

/** El enlace a «Cambiar modelo a estos {n}» con los productos de las filas elegidas (sin repetir los de varias sucursales). */
export function enlaceModelos(sugerencias: Sugerencia[], elegidas: ReadonlySet<string>): { href: string; n: number } | null {
  const ids = [...new Set(sugerencias.filter((s) => elegidas.has(s.id) && s.producto_id).map((s) => s.producto_id as string))];
  if (ids.length === 0) return null;
  return { href: `/sugerencias/modelos?${ids.map((id) => `p=${encodeURIComponent(id)}`).join("&")}`, n: ids.length };
}

export function Lista({
  sugerencias,
  filtro,
  puedeArmar,
  puedeCambiarModelo = false,
}: {
  sugerencias: Sugerencia[];
  filtro: string | undefined;
  puedeArmar: boolean;
  puedeCambiarModelo?: boolean;
}) {
  const [buscar, setBuscar] = useState("");
  const [proveedor, setProveedor] = useState("");
  const [soloCompra, setSoloCompra] = useState(filtro === undefined);
  const inicial = filtro === "riesgo" || filtro === "sobrestock" || filtro === "en_rango" ? filtro : "";
  const [semaforo, setSemaforo] = useState<Semaforo | "">(inicial);
  const [elegidas, setElegidas] = useState<Set<string>>(new Set());
  const [verFiltros, setVerFiltros] = useState(false);
  const [entendidas, setEntendidas] = useState<Set<string>>(new Set());
  const proveedores = useMemo(() => [...new Set(sugerencias.map((s) => s.proveedor).filter((p) => p !== null))].sort(), [sugerencias]);
  const b = sinTildes(buscar.trim());
  const lista = sugerencias.filter((s) => {
    if (b) return sinTildes(`${s.codigo} ${s.descripcion ?? ""}`).includes(b);
    if (proveedor && s.proveedor !== proveedor) return false;
    if (soloCompra && s.cantidad_final <= 0) return false;
    return !semaforo || semaforoDe(s) === semaforo;
  });
  const ordenables = lista.filter((s) => ordenable(s, entendidas));
  const todasElegidas = ordenables.length > 0 && ordenables.every((s) => elegidas.has(s.id));
  const marcar = (ids: string[], si: boolean) =>
    setElegidas((antes) => {
      const nuevas = new Set(antes);
      for (const id of ids) {
        if (si) nuevas.add(id);
        else nuevas.delete(id);
      }
      return nuevas;
    });
  const entender = (id: string, si: boolean) => {
    setEntendidas((antes) => {
      const nuevas = new Set(antes);
      if (si) nuevas.add(id);
      else nuevas.delete(id);
      return nuevas;
    });
    if (!si) marcar([id], false);
  };
  const provisional = (s: Sugerencia) =>
    s.es_referencial && conCompra(s) ? (
      <label className="check sec">
        <input type="checkbox" checked={entendidas.has(s.id)} onChange={(e) => entender(s.id, e.target.checked)} />
        {TEXTO_PROVISIONAL}
      </label>
    ) : null;
  // Lo que se repite igual en todas las filas no informa nada fila por fila: va una sola vez.
  const bandaComun = sugerencias.length > 0 && sugerencias.every((s) => s.banda_historia === sugerencias[0].banda_historia) ? sugerencias[0].banda_historia : undefined;
  const notaBanda = bandaComun ? NOTA_BANDA[bandaComun] : undefined;
  const motivoComun = sugerencias.length > 1 && sugerencias.every((s) => s.motivo_texto === sugerencias[0].motivo_texto) ? sugerencias[0].motivo_texto : null;
  const banda = (s: Sugerencia) => {
    if (notaBanda) return null;
    const etiqueta = s.banda_historia ? ETIQUETA_BANDA[s.banda_historia] : undefined;
    return etiqueta ? <span className={`chip ${etiqueta[1]}`}>{etiqueta[0]}</span> : null;
  };
  const modelos = puedeCambiarModelo ? enlaceModelos(sugerencias, elegidas) : null;
  const valorElegido = sugerencias.filter((s) => elegidas.has(s.id)).reduce((t, s) => t + s.cantidad_final * (s.costo_unitario_clp ?? 0), 0);
  return (
    <>
      <button className="btn sec2 sug-ver-filtros" type="button" aria-expanded={verFiltros} aria-controls="sug-filtros" onClick={() => setVerFiltros((v) => !v)}>
        {verFiltros ? "Ocultar filtros" : "Filtrar productos"}
      </button>
      <form
        id="sug-filtros"
        className={verFiltros ? "filtros tarjeta" : "filtros tarjeta sug-filtros--cerrados"}
        role="search"
        aria-label="Filtros de sugerencias"
        onSubmit={(e) => e.preventDefault()}
      >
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
        <div className="campo">
          <label htmlFor="f-sem">Semáforo</label>
          <select id="f-sem" value={semaforo} onChange={(e) => setSemaforo(e.target.value as Semaforo | "")}>
            <option value="">Todos</option>
            <option value="riesgo">Riesgo de quiebre</option>
            <option value="sobrestock">Sobrestock</option>
            <option value="en_rango">En rango</option>
          </select>
        </div>
        <label className="check"><input type="checkbox" checked={soloCompra} onChange={(e) => setSoloCompra(e.target.checked)} />Solo con compra</label>
      </form>
      <div className="acciones-fila entre mb">
        <p className="sin-margen"><strong>{lista.length}</strong> productos</p>
      </div>
      <p className="sec">{LEYENDA_APROBACION}</p>
      {motivoComun && lista.length > 0 && <p className="sin-margen mb">Para todos: {motivoComun}</p>}
      {lista.length === 0 && <div className="tarjeta"><p className="sin-margen">No hay productos con estos filtros.</p></div>}
      {lista.length > 0 && (
        <div className={motivoComun ? "sug-lista sug-lista--motivo-comun" : "sug-lista"}>
          <div className="tabla-cont tabla-sug">
            <table>
              <caption className="oculto-visual">Sugerencias de compra por producto</caption>
              <thead>
                <tr>
                  {puedeArmar && (
                    <th scope="col">
                      <input type="checkbox" aria-label="Elegir todos los visibles" checked={todasElegidas} disabled={ordenables.length === 0} onChange={(e) => marcar(ordenables.map((s) => s.id), e.target.checked)} />
                    </th>
                  )}
                  <th scope="col">Producto</th>
                  {AYUDAS.map(([t, a, numero, clase]) => (
                    <th scope="col" key={t} className={[numero ? "num" : "", clase ?? ""].join(" ").trim() || undefined}>
                      <span className="ayuda-col" title={a}>{t}</span>
                    </th>
                  ))}
                  <th scope="col" className="sug-col-motivo">Motivo</th>
                </tr>
              </thead>
              <tbody>
                {lista.map((s) => (
                  <tr key={s.id}>
                    {puedeArmar && (
                      <td>
                        <input type="checkbox" aria-label={`Elegir ${s.descripcion ?? s.codigo}`} checked={elegidas.has(s.id)} disabled={!ordenable(s, entendidas)} onChange={(e) => marcar([s.id], e.target.checked)} />
                        {provisional(s)}
                      </td>
                    )}
                    <td className="prod">
                      <Link href={`/sugerencias/${s.id}`}>{s.descripcion ?? s.codigo}</Link>
                      <div className="cod">{s.codigo}</div>
                      <div className="sec">{s.proveedor ?? "Sin proveedor"}</div>
                      <span className={`chip ${COLOR_SEMAFORO[semaforoDe(s)]}`}>{TEXTO_SEMAFORO[semaforoDe(s)]}</span> {banda(s)}
                      {s.modelo_elegido_por_ti && <span className="chip">Modelo elegido por ti</span>}
                      {s.no_reponer && <span className="chip gris">No reponer</span>}
                      <p className="sug-motivo-en-producto sec">{s.motivo_texto}</p>
                    </td>
                    <td className="num">
                      {n(Math.max(0, s.stock_fisico ?? 0))} u
                      {(s.stock_fisico ?? 0) < 0 && <div className="sec">físico {n(s.stock_fisico ?? 0)} u</div>}
                      {s.transito > 0 && <div className="sec">{n(s.transito)} u en camino</div>}
                    </td>
                    <td className="num">
                      {s.dias_para_agotar === null ? "Sin ventas" : `${n(s.dias_para_agotar, 1)} d`}
                      {s.dd > 0 && <div className="sec">vende {n(s.dd, 2)} al día</div>}
                    </td>
                    <td className="num sug-col-nivel">{n(s.nivel_objetivo)} u</td>
                    <td className="num">
                      <strong>{n(s.cantidad_final)} u</strong>
                      <div className="sec sug-nivel-en-compra">llena hasta {n(s.nivel_objetivo)} u</div>
                      {s.cantidad_ajustada !== null && (
                        <div className="sec">
                          Abasto sugirió {n(s.sugerido)} u{s.motivo_ajuste ? `. ${s.motivo_ajuste}` : ""}
                        </div>
                      )}
                    </td>
                    <td className="num">{s.cantidad_final > 0 ? clp(s.cantidad_final * (s.costo_unitario_clp ?? 0)) : "No compras"}</td>
                    <td className="pol sug-col-motivo">{s.motivo_texto}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="tarjetas-movil">
            {lista.map((s) => (
              <article className="tarjeta" key={s.id}>
                {puedeArmar && (
                  <label className="check">
                    <input type="checkbox" checked={elegidas.has(s.id)} disabled={!ordenable(s, entendidas)} onChange={(e) => marcar([s.id], e.target.checked)} />
                    Elegir
                  </label>
                )}
                {puedeArmar && provisional(s)}
                <Link href={`/sugerencias/${s.id}`}><strong>{s.descripcion ?? s.codigo}</strong></Link>
                <div className="chips">
                  <span className={`chip ${COLOR_SEMAFORO[semaforoDe(s)]}`}>{TEXTO_SEMAFORO[semaforoDe(s)]}</span> {banda(s)}
                  {s.no_reponer && <span className="chip gris">No reponer</span>}
                </div>
                <div className="cod">{s.codigo}</div>
                <div className="sec">{s.proveedor ?? "Sin proveedor"}</div>
                <div className="fila-dato"><span>A comprar</span><strong>{n(s.cantidad_final)} u</strong></div>
                <div className="fila-dato"><span>Valor</span><span>{s.cantidad_final > 0 ? clp(s.cantidad_final * (s.costo_unitario_clp ?? 0)) : "No compras"}</span></div>
                <div className="fila-dato"><span>Disponible</span><span>{n(Math.max(0, s.stock_fisico ?? 0))} u</span></div>
              </article>
            ))}
          </div>
          {puedeArmar && (
            // Al final de la lista y fija abajo mientras se recorre: quien marca productos al final no tiene que volver a subir.
            <form action={armarOrdenes} className="sug-barra" aria-label="Crear una orden con los elegidos">
              {[...elegidas].map((id) => <input key={id} type="hidden" name="sugerencia" value={id} />)}
              {[...elegidas].filter((id) => entendidas.has(id)).map((id) => <input key={`p-${id}`} type="hidden" name="provisional" value={id} />)}
              <span className="sug-barra__total">
                {elegidas.size} elegidos, por {clp(valorElegido)}
              </span>
              <button className={elegidas.size > 0 ? "btn" : "btn sec2"} type="submit" disabled={elegidas.size === 0}>
                Crear OC con los elegidos
              </button>
              {modelos && <Link className="btn sec2" href={modelos.href}>Cambiar modelo a estos {modelos.n}</Link>}
            </form>
          )}
        </div>
      )}
      {notaBanda && <p className="sec mt">{notaBanda}</p>}
      <p className="sec mt">Los días que te alcanza van en días (d) y la venta diaria en unidades por día. Todos los montos sin IVA.</p>
    </>
  );
}
