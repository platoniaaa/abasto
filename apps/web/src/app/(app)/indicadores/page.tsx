import type { Metadata } from "next";
import Link from "next/link";

import { llamarApi } from "../../../lib/api";
import { clp, num } from "../../../lib/flujo";
import { IconoSemaforo } from "../IconoSemaforo";
import { type Indicador04, type Tablero, TEXTO_SALUD, fecha } from "../tablero";
import { type AhorroMedido, SeccionAhorroMedido } from "./AhorroMedido";

export const metadata: Metadata = { title: "Indicadores" };

// RF-IND-010.CA1: cada indicador de inventario junto a uno de servicio, en cuatro preguntas.
const GRUPOS = ["¿Me falta lo importante?", "¿Cuánto me cuesta?", "¿Tengo plata dormida?", "¿Me sirve Abasto?"];

function valor(i: Indicador04): string {
  if (i.valor === null) return "—";
  if (i.unidad === "CLP") return clp(i.valor);
  return `${num(i.valor, 1)} ${i.unidad ?? ""}`.trim();
}

function Detalle({ i }: { i: Indicador04 }) {
  const d = i.detalle as Record<string, number | string | boolean | number[] | null | undefined>;
  const filas: [string, string][] = [];
  if (i.clave === "dias_inventario" && i.estado === "calculado") {
    filas.push(["Inventario promedio a costo", clp(Number(d.inventario_promedio_clp))]);
    filas.push(["Venta del mes a costo", clp(Number(d.cmv_clp))]);
    filas.push(["Días hábiles del mes", String(d.dias_habiles)]);
    filas.push(["Días con foto de stock", String(d.dias_medidos)]);
  }
  if (i.clave === "exceso") {
    filas.push(["Productos con exceso", String(d.productos)]);
    if (typeof d.drenado_clp === "number") filas.push([d.drenado_clp >= 0 ? "Drenado este mes" : "Aumentó este mes", clp(Math.abs(d.drenado_clp))]);
    if (typeof d.drenado_motivo === "string") filas.push(["Exceso drenado", d.drenado_motivo]);
  }
  if (i.clave === "sin_movimiento") {
    filas.push(["De 180 a 269 días", clp(Number(d.desde_180))]);
    filas.push(["De 270 a 359 días", clp(Number(d.desde_270))]);
    filas.push(["360 días o más", clp(Number(d.desde_360))]);
  }
  if (i.clave === "costo_mantener" && Array.isArray(d.rango_clp)) {
    filas.push(["Estimado: con un costo anual de 15% a 35%", `${clp(d.rango_clp[0])} a ${clp(d.rango_clp[1])}`]);
  }
  if (i.clave === "disponibilidad_ab" && typeof d.productos_en_cero_hoy === "number") {
    filas.push(["Productos en cero hoy", String(d.productos_en_cero_hoy)]);
  }
  return (
    <details className="ayuda">
      <summary>¿Cómo se calcula?</summary>
      <p>{i.como_se_calcula}</p>
      {filas.length > 0 && (
        <ul className="lista-limpia">
          {filas.map(([a, b]) => (
            <li className="fila-dato" key={a}><span>{a}</span><span>{b}</span></li>
          ))}
        </ul>
      )}
    </details>
  );
}

function Tarjeta({ i }: { i: Indicador04 }) {
  return (
    <article className="tarjeta" aria-labelledby={`ind-${i.clave}`} data-indicador={i.clave}>
      <div className="acciones-fila entre">
        <h3 id={`ind-${i.clave}`} className="sin-margen">{i.titulo}</h3>
        {i.estado === "faltan_datos" && <span className="chip gris">Faltan datos</span>}
        {i.detalle.estimado === true && <span className="chip neutro">Estimado</span>}
      </div>
      {i.estado === "calculado" ? (
        <>
          <div className="cifra">{valor(i)}</div>
          {i.texto && <p className="sec sin-margen">{i.texto}</p>}
        </>
      ) : (
        <p className="sec">{i.motivo}</p>
      )}
      <Detalle i={i} />
    </article>
  );
}

export default async function Indicadores() {
  const [r, rMedido] = await Promise.all([
    llamarApi<Tablero>("/api/v1/indicadores/tablero"),
    llamarApi<AhorroMedido>("/api/v1/ahorro/medido"),
  ]);
  if (!r.ok) return <div className="aviso error"><p>{r.error.mensaje}</p></div>;
  const t = r.datos;
  const color = t.salud.color;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Indicadores</h1>
          <p className="sec sin-margen">
            {t.corrida ? `Mes en curso, al ${fecha(t.corrida.fecha_corte)}` : "Todavía no hay cálculo"}
          </p>
        </div>
      </div>
      <section className="tarjeta mb" aria-labelledby="t-salud">
        <div className="acciones-fila">
          <h2 id="t-salud" className="sin-margen">Salud de tus datos</h2>
          <span className={`chip ${color}`}>
            <IconoSemaforo color={color === "amarillo" ? "ambar" : color} />
            {TEXTO_SALUD[color]}
          </span>
        </div>
        <ul className="lista-limpia">
          <li className="fila-dato"><span>Últimos datos de stock</span><span>{fecha(t.datos.stock_fecha)}</span></li>
          <li className="fila-dato"><span>Últimos datos de ventas</span><span>{fecha(t.datos.ventas_hasta)}</span></li>
          <li className="fila-dato"><span>Días desde la última carga de stock</span><span>{t.salud.dias_sin_stock ?? "—"}</span></li>
          <li className="fila-dato"><span>Productos con stock negativo</span><span>{num(t.salud.fraccion_negativos * 100, 1)}%</span></li>
        </ul>
      </section>
      {t.indicadores_04.length === 0 ? (
        <p className="tarjeta">Cuando tengas un cálculo, aquí verás tus indicadores. <Link href="/inicio">Ir a Inicio</Link></p>
      ) : (
        GRUPOS.map((g) => {
          const del_grupo = t.indicadores_04.filter((i) => i.grupo === g);
          return (
            <section className="mb" aria-label={g} key={g}>
              <h2>{g}</h2>
              <div className={del_grupo.length > 1 ? "grid g2" : "grid"}>
                {del_grupo.map((i) => (
                  <Tarjeta i={i} key={i.clave} />
                ))}
              </div>
            </section>
          );
        })
      )}
      {/* RF-IND-010.CA8: lo medido contra la línea base va debajo de los indicadores. */}
      {rMedido.ok && <SeccionAhorroMedido m={rMedido.datos} />}
      <p className="sec">Indicadores de toda la empresa, valorizados a costo y sin IVA. Lo que dice &quot;Faltan datos&quot; aparece cuando cargues lo que pide.</p>
    </>
  );
}
