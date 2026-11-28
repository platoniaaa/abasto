// Lo que comparten la lista de Ventas y el detalle de un producto: filtros en la dirección, avisos propios y celdas.
import type { components } from "../../../api/esquema";
import { Aviso } from "../../../componentes/Aviso";
import { type ColumnaTabla, Tabla } from "../../../componentes/Tabla";
import { type Consulta, lista, uno } from "../../../lib/consulta";
import { cantidad, diaEnSantiago, fecha, mesLargo } from "../../../lib/formato";

type Hueco = components["schemas"]["Hueco"];
type DatoAviso = components["schemas"]["AvisoDato"];
type Total = components["schemas"]["TotalUnidadVentas"];

/** Los avisos que hablan solo de stock no van en estas pantallas. */
const SOLO_DE_STOCK: ReadonlySet<string> = new Set([
  "stock_atrasado",
  "stock_incompleto",
  "stock_anterior_a_ventas",
  "sin_stock",
]);
export const avisosDeVentas = (avisos: readonly DatoAviso[]) =>
  avisos.filter((a) => !SOLO_DE_STOCK.has(a.codigo));

export function leerFiltros(consulta: Consulta) {
  return {
    mesDesde: uno(consulta.mes_desde),
    mesHasta: uno(consulta.mes_hasta),
    sucursales: lista(consulta.sucursal_id),
    q: uno(consulta.q),
    orden: uno(consulta.orden),
    cursor: uno(consulta.cursor),
  };
}
export type Filtros = ReturnType<typeof leerFiltros>;

/** Los filtros como van en la dirección, sin el cursor: la pantalla y la API usan los mismos nombres. */
export function parametros(f: Filtros): URLSearchParams {
  const p = new URLSearchParams();
  const valores = {
    mes_desde: f.mesDesde,
    mes_hasta: f.mesHasta,
    sucursal_id: f.sucursales.join(","),
    q: f.q,
    orden: f.orden,
  };
  for (const [nombre, valor] of Object.entries(valores))
    if (valor) p.set(nombre, valor);
  return p;
}

export function direccion(f: Filtros, cursor?: string): string {
  const p = parametros(f);
  if (cursor) p.set("cursor", cursor);
  return p.size > 0 ? `/ventas?${p}` : "/ventas";
}

export const netas = (n: number | null) =>
  n === null ? "Sin datos" : cantidad(n);

/** Sin número: `—`, porque lo informado por mes llega en neto. Con ventas diarias y mensuales juntas, la suma es solo de las diarias. */
export function devoluciones(n: number | null, soloDiarias = false) {
  if (n === null) return "—";
  return (
    <>
      {cantidad(n)}
      {soloDiarias && <span className="sec">solo ventas diarias</span>}
    </>
  );
}

const COLUMNAS_DE_TOTALES: ColumnaTabla<Total>[] = [
  {
    clave: "unidad",
    titulo: "Unidad",
    celda: (t) => t.unidad,
    encabezadoFila: true,
  },
  {
    clave: "netas",
    titulo: "Unidades netas",
    celda: (t) => cantidad(t.netas),
    numerica: true,
  },
  {
    clave: "devoluciones",
    titulo: "Devoluciones",
    celda: (t) => devoluciones(t.devoluciones, t.devoluciones_solo_diarias),
    numerica: true,
  },
];

/** Los totales por unidad que calculó la API, con el texto del recorte del plan al lado. */
export function Totales({
  totales,
  recorte,
}: {
  totales: readonly Total[];
  recorte: string | null;
}) {
  return (
    <>
      <Tabla
        titulo="Totales por unidad"
        columnas={COLUMNAS_DE_TOTALES}
        filas={totales}
        clave={(t) => t.unidad}
        vacio="Sin datos"
        tarjetas
      />
      {recorte && <p className="sec">{recorte}</p>}
    </>
  );
}

function textoDeHueco(h: Hueco): string {
  const mas = h.mas > 0 ? ` y ${cantidad(h.mas)} más` : "";
  const fechas = `${h.fechas.map((f) => fecha(f)).join(", ")}${mas}`;
  return `${h.sucursal}: ${cantidad(h.dias)} días hábiles sin ninguna venta cargada (${fechas}). Puede que no se haya vendido o que falte subirlos.`;
}

/** Los avisos propios de Ventas, antes de las tablas. */
export function AvisosDeVentas({
  enCurso,
  huecos,
  hayMensuales,
}: {
  enCurso?: string | null;
  huecos: readonly Hueco[];
  hayMensuales: boolean;
}) {
  const textos = [
    ...(enCurso ? [enCurso] : []),
    ...huecos.map(textoDeHueco),
    ...(hayMensuales
      ? ["Hay ventas informadas por mes: se muestran solo como total del mes."]
      : []),
  ];
  return (
    <>
      {textos.map((t) => (
        <Aviso key={t}>{t}</Aviso>
      ))}
    </>
  );
}

/** Lo que la API trae en la lista y en el detalle de un producto para avisar el mes en curso. */
type ConPeriodo = {
  periodo_desde: string;
  periodo_hasta: string;
  datos_hasta: string | null;
  frescura: { calculada_en: string };
};

/** El aviso del mes en curso, si el período lo incluye. «Hoy» es el día en Santiago en que respondió la API. */
export function textoDelMesEnCurso(datos: ConPeriodo): string | null {
  const mes = diaEnSantiago(datos.frescura.calculada_en).slice(0, 7);
  if (
    datos.datos_hasta === null ||
    mes < datos.periodo_desde.slice(0, 7) ||
    mes > datos.periodo_hasta.slice(0, 7)
  )
    return null;
  const nombre = mesLargo(mes);
  const conMayuscula = `${nombre.charAt(0).toUpperCase()}${nombre.slice(1)}`;
  return `${conMayuscula} está en curso: ventas hasta el ${fecha(datos.datos_hasta)}. No lo compares con un mes completo.`;
}
