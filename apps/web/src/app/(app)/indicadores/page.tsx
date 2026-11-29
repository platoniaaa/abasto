import type { Metadata } from "next";
import Link from "next/link";

import { llamarApi } from "../../../lib/api";
import { clp, num } from "../../../lib/flujo";
import { IconoSemaforo } from "../IconoSemaforo";
import { type CausaSalud, type Indicador04, type Tablero, TEXTO_SALUD, fecha, motivoSalud } from "../tablero";
import { type AhorroMedido, SeccionAhorroMedido } from "./AhorroMedido";

export const metadata: Metadata = { title: "Indicadores" };

// RF-IND-010.CA1: cada indicador de inventario junto a uno de servicio, en cuatro preguntas.
const GRUPOS = ["¿Me falta lo importante?", "¿Cuánto me cuesta?", "¿Tengo plata dormida?", "¿Me sirve Abasto?"];

/** El nombre de cada indicador en palabras del dueño (la API trae el nombre técnico; queda en «¿Cómo se calcula?»). */
const TITULO: Record<string, string> = {
  dias_inventario: "Cuántos días te dura el stock",
  venta_perdida: "Venta que se te escapó por falta de stock",
  exceso: "Plata de más en bodega",
  sin_movimiento: "Plata parada hace más de 6 meses",
  costo_mantener: "Lo que te cuesta guardar tu stock",
  adherencia: "Cuánto sigues las sugerencias",
};

/** Cuando falta algo: qué falta, en una frase, y UN botón con el siguiente paso. */
const FALTA: Record<string, { texto: string; accion: { texto: string; href: string } }> = {
  dias_inventario: { texto: "Me falta tu stock de este mes para calcularlo.", accion: { texto: "Subir mi stock", href: "/datos" } },
  venta_perdida: {
    texto: "Me faltan tus precios de venta y tu stock de cada día para estimarla.",
    accion: { texto: "Subir mis precios de venta", href: "/datos" },
  },
  exceso: { texto: "Me falta tu stock de este mes para calcularlo.", accion: { texto: "Subir mi stock", href: "/datos" } },
  sin_movimiento: { texto: "Me falta tu stock de este mes para calcularlo.", accion: { texto: "Subir mi stock", href: "/datos" } },
  costo_mantener: { texto: "Me falta tu stock de este mes para calcularlo.", accion: { texto: "Subir mi stock", href: "/datos" } },
  adherencia: {
    texto: "Lo calculo cuando hayas revisado tus sugerencias y pase una semana desde el cálculo.",
    accion: { texto: "Ver mis sugerencias", href: "/sugerencias" },
  },
};
const FALTA_GENERICO = { texto: "Me faltan datos para calcularlo.", accion: { texto: "Subir mis datos", href: "/datos" } };

/** Lo que se muestra: sin la tarjeta A/B mientras el cálculo no clasifique los productos (no hay nada que el cliente pueda hacer). */
function visibles(indicadores: Indicador04[]): Indicador04[] {
  return indicadores.filter((i) => !(i.clave === "disponibilidad_ab" && i.estado === "faltan_datos"));
}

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
      <p>
        {i.titulo}: {i.como_se_calcula}
      </p>
      {i.estado === "faltan_datos" && i.motivo && <p>{i.motivo}</p>}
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
  const falta = FALTA[i.clave] ?? FALTA_GENERICO;
  // Un cero en plata no es una cifra que mostrar: se dice qué significa (la bajada de la API) sin el «$0».
  const enCero = i.estado === "calculado" && i.unidad === "CLP" && i.valor === 0;
  return (
    <article className="tarjeta" aria-labelledby={`ind-${i.clave}`} data-indicador={i.clave}>
      <div className="acciones-fila entre">
        <h3 id={`ind-${i.clave}`} className="sin-margen">{TITULO[i.clave] ?? i.titulo}</h3>
        {i.estado === "faltan_datos" && <span className="chip gris">Faltan datos</span>}
        {i.detalle.estimado === true && <span className="chip neutro">Estimado</span>}
      </div>
      {i.estado === "calculado" ? (
        <>
          {enCero ? <p className="sin-margen">Por ahora, nada: {i.texto ?? "no hay plata en esto."}</p> : <div className="cifra">{valor(i)}</div>}
          {i.texto && !enCero && <p className="sec sin-margen">{i.texto}</p>}
        </>
      ) : (
        <>
          <p className="sec">{falta.texto}</p>
          <Link className="btn sec2 peq" href={falta.accion.href}>
            {falta.accion.texto}
          </Link>
        </>
      )}
      <Detalle i={i} />
    </article>
  );
}

function FilaSalud({ etiqueta, valor, causa, causas }: { etiqueta: string; valor: string; causa?: CausaSalud; causas: CausaSalud[] }) {
  const marcada = causa !== undefined && causas.includes(causa);
  return (
    <li className={marcada ? "fila-dato fila-dato--causa" : "fila-dato"}>
      <span>{etiqueta}</span>
      <span>
        {valor}
        {marcada && <span className="oculto-visual"> (esto hay que arreglar)</span>}
      </span>
    </li>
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
  const motivo = motivoSalud(t.salud);
  const causas = motivo?.causas ?? [];
  const indicadores = visibles(t.indicadores_04);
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
        {motivo && (
          <p className="sin-margen">
            {motivo.texto}. <Link href="/datos">Ir a Cargas</Link>
          </p>
        )}
        <ul className="lista-limpia">
          <FilaSalud etiqueta="Últimos datos de stock" valor={fecha(t.datos.stock_fecha)} causas={causas} />
          <FilaSalud etiqueta="Últimos datos de ventas" valor={fecha(t.datos.ventas_hasta)} causas={causas} />
          <FilaSalud
            etiqueta="Días desde la última carga de stock"
            valor={t.salud.dias_sin_stock === null ? "Sin carga" : String(t.salud.dias_sin_stock)}
            causa="stock"
            causas={causas}
          />
          <FilaSalud etiqueta="Productos con stock negativo" valor={`${num(t.salud.fraccion_negativos * 100, 1)}%`} causa="negativos" causas={causas} />
        </ul>
      </section>
      {indicadores.length === 0 ? (
        <p className="tarjeta">Cuando tengas un cálculo, aquí verás tus indicadores. <Link href="/inicio">Ir a Inicio</Link></p>
      ) : (
        GRUPOS.map((g) => {
          const del_grupo = indicadores.filter((i) => i.grupo === g);
          if (del_grupo.length === 0) return null;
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
      <p className="sec">Indicadores de toda la empresa, valorizados a costo y sin IVA. Lo que dice «Faltan datos» aparece cuando cargues lo que pide.</p>
    </>
  );
}
