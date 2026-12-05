import Link from "next/link";

import type { components } from "../../../../api/esquema";
import { llamarApi } from "../../../../lib/api";
import { PieHistorial } from "../../../../componentes/app/PieHistorial";
import { clp, num } from "../../../../lib/flujo";
import { puedo } from "../../../../lib/rol";
import { ajustar, guardarMesesFuertes, marcarTemporada } from "../../acciones";
import { BotonAbastin } from "../../PanelAbastin";
import { ETIQUETA_BANDA, LEYENDA_APROBACION, type Sugerencia } from "../Lista";
import { TablaModelos, type VistaModelos } from "../modelos/TablaModelos";
import { Ajustar } from "./Ajustar";

// La política efectiva en palabras (03 RF-MOT-047.CA5: las clases se ven solo en el detalle).
const TEXTO_MODO: Record<string, string> = {
  periodico: "Reposición periódica",
  minimo_maximo: "Mínimo y máximo revisado a diario",
  contra_pedido: "Se compra contra pedido",
  minimo_fijo: "Mínimo fijo",
  no_comprar: "No comprar",
};

type Esquema = components["schemas"]["SugerenciaDetalle"];
export type Detalle = { sugerencia: Sugerencia; ventas: { mes: string; unidades: number }[] } & Partial<
  Pick<Esquema, "formula" | "datos_usados" | "explicacion_pasos" | "modelo_elegido_por_ti" | "politica_elegida" | "detalle_incompleto">
>;

const SEMAFORO: Record<string, string> = { verde: "verde (confiable)", amarillo: "amarillo (revisar)", rojo: "rojo (provisional)" };
const fechaCorta = (iso: string) => iso.split("-").reverse().join("-");
/** Los motivos y lo que escribe la persona ya son frases: se juntan sin repetir el punto. */
const sinPuntoFinal = (texto: string) => texto.trim().replace(/\.+$/, "");
const minusculaInicial = (texto: string) => texto.charAt(0).toLowerCase() + texto.slice(1);

/** «¿Por qué esta cantidad?» (confianza T4): el modelo, la fórmula en símbolos y con los números del producto, y los datos. */
function PorQue({ d }: { d: Detalle }) {
  const s = d.sugerencia;
  const du = d.datos_usados;
  return (
    <section className="tarjeta" aria-labelledby="d-porque">
      <h2 id="d-porque">¿Por qué esta cantidad?</h2>
      <p className="sec">{LEYENDA_APROBACION}</p>
      <p>{s.motivo_texto}</p>
      {s.modo && <p className="sin-margen">Modelo: <strong>{TEXTO_MODO[s.modo] ?? s.modo}</strong></p>}
      {d.modelo_elegido_por_ti && d.politica_elegida && (
        <p className="aviso info">Este modelo lo elegiste tú el {fechaCorta(d.politica_elegida.fecha)}. Motivo: {sinPuntoFinal(d.politica_elegida.motivo)}.</p>
      )}
      {d.formula && (
        <>
          <h3 className="etq">La fórmula</h3>
          <p className="formula"><code>{d.formula.simbolica}</code></p>
          <h3 className="etq">Con tus números</h3>
          <p className="formula"><code>{d.formula.con_numeros}</code></p>
        </>
      )}
      {du && (
        <>
          <h3 className="etq">Datos que usé</h3>
          <ul className="sin-margen">
            <li>{du.meses_ventas} meses de ventas ({num(du.dias_ventas, 0)} días).</li>
            <li>Plazo: {num(du.plazo_dias_habiles, 1)} días hábiles ({du.fuente_plazo_texto}).</li>
            <li>En bodega: {du.stock === null ? "sin dato" : `${num(du.stock, 0)} u`} · en camino: {num(du.transito, 0)} u · vendido por entregar: {num(du.comprometido, 0)} u.</li>
            <li>
              Confianza: {SEMAFORO[du.semaforo] ?? du.semaforo}.
              {du.semaforo_motivos.length > 0 && ` Ojo: ${du.semaforo_motivos.map((m) => minusculaInicial(sinPuntoFinal(m))).join("; ")}.`}
            </li>
          </ul>
        </>
      )}
      {d.detalle_incompleto && <p className="sec">{d.detalle_incompleto}</p>}
      <h3 className="etq">Paso a paso</h3>
      <ol className="sin-margen">
        {s.explicacion.map((paso) => <li key={paso}>{paso}</li>)}
      </ol>
    </section>
  );
}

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

type Producto = components["schemas"]["ProductoSalida"];
const BANDERAS_TEMPORADA = ["ESTACIONAL_CANDIDATO", "ESTACIONAL_NO_VALIDADO"];
const BANDERAS_ALTA = ["TEMPORADA_ALTA_CANDIDATA", "TEMPORADA_ALTA_NO_VALIDADA", "TEMPORADA_ALTA_SIN_FACTOR", "TEMPORADA_ALTA_DECLARADA"];
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

/** La bandera ESTACIONAL_CANDIDATO pide confirmar la temporada; aquí la persona la marca o la quita. */
function Temporada({ p, destino }: { p: Producto; destino: string }) {
  const valor = !p.es_estacional_declarado;
  return (
    <section className="tarjeta" aria-labelledby="d-temporada">
      <h2 id="d-temporada">Temporada</h2>
      <p>{p.es_estacional_declarado ? "Lo marcaste como de temporada." : "Parece un producto de temporada: confírmalo."}</p>
      <form action={marcarTemporada.bind(null, p.id, p.revision, valor, destino)}>
        <button className={valor ? "btn" : "btn sec2"} type="submit">{valor ? "Sí, es de temporada" : "Ya no es de temporada"}</button>
      </form>
    </section>
  );
}

type FechaEspecial = components["schemas"]["Fecha"];

function nombreMes(f: FechaEspecial): string {
  return f.movil ? "marzo o abril, según el año" : MESES[f.mes - 1];
}

/**
 * Los meses fuertes de un producto que se vende todo el año: por mes (no se mueven) o por fecha especial del calendario de la
 * empresa (si la fecha cambia de mes, Abasto la sigue). Va en todo producto que no es de temporada, con o sin bandera
 * TEMPORADA_ALTA_* del motor, para que se puedan marcar antes de tener un año de ventas y quitar lo que se marcó.
 */
function MesesFuertes({ p, fechas, destino, pregunta }: { p: Producto; fechas: FechaEspecial[]; destino: string; pregunta: boolean }) {
  const marcados = p.meses_alta ?? [];
  const fechasMarcadas = p.fechas_alta ?? [];
  const todo = [...marcados.map((m) => MESES[m - 1]), ...fechasMarcadas];
  return (
    <section className="tarjeta" aria-labelledby="d-meses-fuertes">
      <h2 id="d-meses-fuertes">Meses fuertes</h2>
      <p>
        {todo.length
          ? `Lo marcaste con más venta en ${todo.join(", ")}.`
          : pregunta
            ? "Abasto tiene una pregunta sobre los meses en que se vende más: márcalos aquí si es así."
            : "Si se vende más en algunos meses o fechas, márcalos, por ejemplo Fiestas Patrias."}{" "}
        Abasto compra antes de esos meses y, cuando pasan, vuelve a lo normal para no comprar de más.
      </p>
      <form action={guardarMesesFuertes.bind(null, p.id, p.revision, destino)}>
        {fechas.length > 0 && (
          <fieldset className="campo">
            <legend>Fechas especiales en que vende más</legend>
            {fechas.map((f) => (
              <label key={f.nombre} className="opcion">
                <input type="checkbox" name="fecha" value={f.nombre} defaultChecked={fechasMarcadas.includes(f.nombre)} /> {f.nombre}{" "}
                <span className="sec">({nombreMes(f)})</span>
              </label>
            ))}
            <p className="sec">Si cambias una fecha de mes en Configuración, Abasto la sigue.</p>
          </fieldset>
        )}
        <fieldset className="campo">
          <legend>Meses en que vende más</legend>
          {MESES.map((nombre, i) => (
            <label key={nombre} className="opcion">
              <input type="checkbox" name="mes" value={i + 1} defaultChecked={marcados.includes(i + 1)} /> {nombre}
            </label>
          ))}
        </fieldset>
        <div className="campo">
          <label htmlFor="factor-alta">Cuántas veces más vende en esos meses (opcional)</label>
          <input id="factor-alta" name="factor" type="text" inputMode="decimal" placeholder="Por ejemplo 2" defaultValue={p.factor_alta_declarado == null ? "" : p.factor_alta_declarado.toLocaleString("es-CL")} aria-describedby="factor-alta-ayuda" />
          <p id="factor-alta-ayuda" className="sec">Con un año de ventas Abasto lo mide solo; mientras tanto usa lo que digas. Para quitarlos, desmarca todo y guarda.</p>
        </div>
        <button className="btn" type="submit">Guardar meses fuertes</button>
      </form>
    </section>
  );
}

type Busqueda = { error?: string; ok?: string; modelos?: string; confirmar?: string };

export default async function DetalleSugerencia({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<Busqueda> }) {
  const { id } = await params;
  const { error, ok, modelos, confirmar } = await searchParams;
  const [r, puedeCambiar, puedeEditarProducto] = await Promise.all([
    llamarApi<Detalle>(`/api/v1/sugerencias/${id}`),
    puedo("motor.editar"),
    puedo("productos.editar"),
  ]);
  if (!r.ok) return <p>No encontré ese producto. <Link href="/sugerencias">Volver a Sugerencias</Link></p>;
  const { sugerencia: s, ventas } = r.datos;
  const producto = s.producto_id ?? null;
  const vista =
    modelos === "1" && puedeCambiar && producto
      ? await llamarApi<VistaModelos>("/api/v1/modelos/vista_previa", { metodo: "POST", cuerpo: { alcance: "producto", producto_ids: [producto] } })
      : null;
  const pideTemporada = s.banderas?.some((b) => BANDERAS_TEMPORADA.includes(b)) ?? false;
  const pideMesesFuertes = s.banderas?.some((b) => BANDERAS_ALTA.includes(b)) ?? false;
  const [temporada, calendario] =
    puedeEditarProducto && producto
      ? await Promise.all([llamarApi<Producto>(`/api/v1/productos/${producto}`), llamarApi<{ fechas: FechaEspecial[] }>("/api/v1/fechas-especiales")])
      : [null, null];
  const fechas = calendario?.ok ? calendario.datos.fechas : [];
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
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {vista && (
        <section className="tarjeta mb" id="modelos" aria-labelledby="d-modelos">
          <h2 id="d-modelos">Cambiar modelo</h2>
          {vista.ok ? (
            <TablaModelos vista={vista.datos} productoIds={[producto as string]} destino={`/sugerencias/${s.id}`} confirmar={confirmar === "1"} />
          ) : (
            <p className="aviso error">{vista.error.mensaje}</p>
          )}
          <p className="sin-margen"><Link href={`/sugerencias/${s.id}`}>Cerrar sin cambiar</Link></p>
        </section>
      )}
      <div className="grid g2">
        <div className="grid">
          <section className="tarjeta destacada" aria-labelledby="d-comprar">
            <h2 id="d-comprar" className="etq">A comprar</h2>
            <div className="cifra">{num(s.cantidad_final, 0)} u</div>
            <p className="sin-margen">{s.cantidad_final > 0 ? `${clp(s.cantidad_final * (s.costo_unitario_clp ?? 0))} sin IVA` : "Hoy no hace falta comprar"}</p>
            <p className="sec">Abasto pide {num(s.sugerido, 0)}{s.cantidad_ajustada !== null && ` · tu ajuste: ${num(s.cantidad_ajustada, 0)}${s.motivo_ajuste ? ` (${s.motivo_ajuste})` : ""}`}</p>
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
              <Ajustar id={s.id} nombre={nombre} cantidad={s.cantidad_final} sugerido={s.sugerido} resumen={`${num(disponible, 0)} para vender · ${num(s.transito, 0)} en camino · Abasto pide ${num(s.sugerido, 0)}`} />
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
              {puedeCambiar && producto && !vista && (
                <p className="sin-margen"><Link className="btn sec2" href={`/sugerencias/${s.id}?modelos=1#modelos`}>Cambiar modelo</Link></p>
              )}
            </section>
          )}
        </div>
        <div className="grid">
          {temporada?.ok && pideTemporada && <Temporada p={temporada.datos} destino={`/sugerencias/${s.id}`} />}
          {temporada?.ok && !temporada.datos.es_estacional_declarado && (
            <MesesFuertes p={temporada.datos} fechas={fechas} destino={`/sugerencias/${s.id}`} pregunta={pideMesesFuertes} />
          )}
          <PorQue d={r.datos} />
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
