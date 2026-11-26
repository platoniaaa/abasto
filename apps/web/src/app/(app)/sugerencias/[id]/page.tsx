import Link from "next/link";

import { llamarApi } from "../../../../lib/api";
import { PieHistorial } from "../../../../componentes/app/PieHistorial";
import { clp, num } from "../../../../lib/flujo";
import { ajustar } from "../../acciones";
import { BotonAbastin } from "../../PanelAbastin";
import { ETIQUETA_BANDA, LEYENDA_APROBACION, type Sugerencia } from "../Lista";
import { Ajustar } from "./Ajustar";

// La política efectiva en palabras (03 RF-MOT-047.CA5: las clases se ven solo en el detalle).
const TEXTO_MODO: Record<string, string> = {
  periodico: "Reposición periódica",
  minimo_maximo: "Mínimo y máximo revisado a diario",
  contra_pedido: "Se compra contra pedido",
  minimo_fijo: "Mínimo fijo",
  no_comprar: "No comprar",
};

type Detalle ={ sugerencia: Sugerencia; ventas: { mes: string; unidades: number }[] };

function Grafico({ ventas }: { ventas: Detalle["ventas"] }) {
  const alto = Math.max(...ventas.map((v) => v.unidades), 1);
  const ancho = 560 / Math.max(ventas.length, 1);
  return (
    <svg className="serie" viewBox="0 0 560 170" role="img" aria-label={`Venta por mes: ${ventas.map((v) => `${v.mes} ${v.unidades} u`).join(", ")}`}>
      <line x1={0} y1={130} x2={560} y2={130} stroke="#D5DEE2" />
      {ventas.map((v, i) => {
        const h = Math.round((v.unidades / alto) * 110);
        return (
          <g key={v.mes}>
            <rect x={i * ancho + 6} y={130 - h} width={ancho - 12} height={h} rx={3} fill="#0E5A74" />
            <text x={i * ancho + ancho / 2} y={124 - h} fontSize={11} textAnchor="middle" fill="#12262E">{num(v.unidades, 0)}</text>
            <text x={i * ancho + ancho / 2} y={150} fontSize={11} textAnchor="middle" fill="#5B6B73">{v.mes.slice(2)}</text>
          </g>
        );
      })}
    </svg>
  );
}

export default async function DetalleSugerencia({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ error?: string }> }) {
  const { id } = await params;
  const { error } = await searchParams;
  const r = await llamarApi<Detalle>(`/api/v1/sugerencias/${id}`);
  if (!r.ok) return <p>No encontré ese producto. <Link href="/sugerencias">Volver a Sugerencias</Link></p>;
  const { sugerencia: s, ventas } = r.datos;
  const nombre = s.descripcion ?? s.codigo;
  const disponible = Math.max(0, s.stock_fisico ?? 0);
  const banda = s.banda_historia ? ETIQUETA_BANDA[s.banda_historia] : undefined;
  const minimo = s.cantidad_minima_posible ?? null;
  return (
    <>
      <p className="sin-margen"><Link href="/sugerencias">← Volver a Sugerencias</Link></p>
      <div className="encabezado">
        <div>
          <h1>{nombre}</h1>
          <p className="sec sin-margen"><span className="cod">{s.codigo}</span> · {s.proveedor ?? "Sin proveedor"} · {s.sucursal}</p>
        </div>
        <div className="der">
          {s.es_riesgo_quiebre && <span className="chip rojo">Riesgo de quiebre</span>}{" "}
          {banda && <span className={`chip ${banda[1]}`}>{banda[0]}</span>}
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      <div className="grid g2">
        <div className="grid">
          <section className="tarjeta destacada" aria-labelledby="d-comprar">
            <h2 id="d-comprar" className="etq">A comprar</h2>
            <div className="cifra">{num(s.cantidad_final, 0)} u</div>
            <p className="sin-margen">{s.cantidad_final > 0 ? `${clp(s.cantidad_final * (s.costo_unitario_clp ?? 0))} sin IVA` : "Hoy no hace falta comprar"}</p>
            <p className="sec">Abasto pide {num(s.sugerido, 0)}{s.cantidad_ajustada !== null && ` · tu ajuste: ${num(s.cantidad_ajustada, 0)} (${s.motivo_ajuste})`}</p>
            {s.banderas?.includes("TOPE_SUPERADO_POR_TI") && <p className="aviso alerta">Pediste más que el tope prudente. Es tu decisión.</p>}
            {minimo !== null && s.cantidad_final === 0 && (
              <form action={ajustar.bind(null, s.id)} className="aviso info">
                <p className="sin-margen">Lo mínimo que te vende el proveedor es {num(minimo, 0)} u. Si igual lo necesitas, ajústalo tú.</p>
                <input type="hidden" name="cantidad" value={String(minimo)} />
                <input type="hidden" name="motivo" value="Mínimo del proveedor: lo decido yo" />
                <button className="btn sec" type="submit">Usar {num(minimo, 0)}</button>
              </form>
            )}
            <div className="acciones-fila">
              <Ajustar id={s.id} nombre={nombre} cantidad={s.cantidad_final} resumen={`${num(disponible, 0)} para vender · ${num(s.transito, 0)} en camino · Abasto pide ${num(s.sugerido, 0)}`} />
              <BotonAbastin codigo={s.codigo} descripcion={nombre} />
            </div>
          </section>
          <section className="tarjeta" aria-labelledby="d-pos">
            <h2 id="d-pos">Lo que tienes</h2>
            <p>
              {num(disponible, 0)} para vender + {num(s.transito, 0)} en camino.{" "}
              {s.dd > 0 ? `Vendes ${num(s.dd, 2)} u por día hábil${s.dias_para_agotar === null ? "." : `, así que te alcanza para ${num(s.dias_para_agotar, 1)} días.`}` : "No tiene venta registrada."}
            </p>
            {(s.stock_fisico ?? 0) < 0 && <p className="sec">Tu archivo de stock dice {num(s.stock_fisico, 0)} u; lo cuento como 0.</p>}
          </section>
          {s.modo && (
            <section className="tarjeta" aria-labelledby="d-politica">
              <h2 id="d-politica">Política</h2>
              <p>
                {TEXTO_MODO[s.modo] ?? s.modo}
                {s.csl_objetivo != null && ` · nivel de servicio ${num(s.csl_objetivo * 100, 1)}%`}
                {s.quiebres_esperados_anio != null && ` · unos ${num(s.quiebres_esperados_anio, 1)} quiebres al año`}
              </p>
              <p className="sec sin-margen">
                Frecuencia {s.clase_frecuencia ?? "—"} · valor {s.clase_valor ?? "—"}
                {s.plazo_dias_habiles != null && ` · plazo ${num(s.plazo_dias_habiles, 0)} días hábiles`}
                {s.sugerido_unidades_compra != null && s.sugerido > 0 && ` · ${num(s.sugerido_unidades_compra, 2)} ${s.unidad_compra ?? "unidades de compra"}`}
              </p>
              {s.es_referencial && (
                <p className="aviso">Número referencial: para pedirlo tienes que marcar «Entiendo que es provisional» en Sugerencias.</p>
              )}
            </section>
          )}
        </div>
        <div className="grid">
          <section className="tarjeta" aria-labelledby="d-pasos">
            <h2 id="d-pasos">Cómo llegué a este número</h2>
            <p className="sec">{LEYENDA_APROBACION}</p>
            <p>{s.motivo_texto}</p>
            <ol className="sin-margen">
              {s.explicacion.map((paso) => <li key={paso}>{paso}</li>)}
            </ol>
          </section>
          <section className="tarjeta" aria-labelledby="d-ventas">
            <h2 id="d-ventas">Venta de los últimos meses</h2>
            <Grafico ventas={ventas} />
            <p className="sec sin-margen">Unidades vendidas por mes.</p>
            <PieHistorial />
          </section>
        </div>
      </div>
    </>
  );
}
