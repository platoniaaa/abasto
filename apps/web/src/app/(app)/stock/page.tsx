import type { Metadata } from "next";
import Link from "next/link";

import type { components } from "../../../api/esquema";
import { Aviso } from "../../../componentes/Aviso";
import { EstadoVacio } from "../../../componentes/EstadoVacio";
import { AvisoDatos } from "../../../componentes/app/AvisoDatos";
import { FechaDatos, lineasDeStock } from "../../../componentes/app/FechaDatos";
import { Paginacion } from "../../../componentes/app/Paginacion";
import { FiltroSucursales } from "../../../componentes/app/FiltroSucursales";
import { type ColumnaTabla, Tabla } from "../../../componentes/Tabla";
import { type Consulta, lista, uno } from "../../../lib/consulta";
import { pedirDatos, textoDeError } from "../../../lib/datos_ver";
import { cantidad, fecha } from "../../../lib/formato";
import { rolConSucursales } from "../../../lib/permisos";
import { puedo, rolActual } from "../../../lib/rol";

type Salida = components["schemas"]["StockSalida"];
type Fila = components["schemas"]["FilaStock"];
type Totales = components["schemas"]["TotalesStock"];
type TotalUnidad = components["schemas"]["TotalUnidadStock"];
type Frescura = components["schemas"]["Frescura"];
type Sucursal = components["schemas"]["FrescuraSucursal"];

export const metadata: Metadata = { title: "Stock" };

const FILAS_POR_PAGINA = "50";
const SITUACIONES = [
  ["cero", "Solo en cero"],
  ["negativo", "Solo negativos"],
  ["atrasado", "Solo con fecha atrasada"],
  ["sin_dato", "Sin dato de stock"],
] as const;
const ORDENES = [
  ["codigo", "Código"],
  ["descripcion", "Nombre"],
  ["fecha_stock", "Fecha del stock"],
] as const;
/** Los avisos que hablan solo de ventas no van en esta pantalla. */
const SOLO_DE_VENTAS: ReadonlySet<string> = new Set(["ventas_atrasadas", "ventas_dia_parcial", "sin_ventas"]);
const AYUDA =
  "Stock es lo que informó tu sistema. Algunos sistemas, como Bsale, pueden informar el stock disponible, ya descontado lo reservado. Reservado son las unidades que tu archivo marcó como comprometidas. En camino es lo pedido o en traslado que todavía no llega. Recibido después del stock ya llegó según Abasto y tu stock aún no lo cuenta; lo recibido el mismo día del stock se considera incluido. Sugerencias descuenta lo reservado y lo que sale en traslado, y junta los productos reemplazados: por eso su número puede ser distinto.";

function leerFiltros(consulta: Consulta) {
  return {
    sucursales: lista(consulta.sucursal_id),
    q: uno(consulta.q),
    situacion: lista(consulta.situacion),
    orden: uno(consulta.orden),
    cursor: uno(consulta.cursor),
  };
}
type Filtros = ReturnType<typeof leerFiltros>;

/** Los filtros como van en la dirección, sin el cursor: la pantalla y la API usan los mismos nombres. */
function parametros(f: Filtros): URLSearchParams {
  const p = new URLSearchParams();
  const valores = { sucursal_id: f.sucursales.join(","), q: f.q, situacion: f.situacion.join(","), orden: f.orden };
  for (const [nombre, valor] of Object.entries(valores)) if (valor) p.set(nombre, valor);
  return p;
}

function direccion(f: Filtros, cursor?: string): string {
  const p = parametros(f);
  if (cursor) p.set("cursor", cursor);
  return p.size > 0 ? `/stock?${p}` : "/stock";
}

const numero = (n: number | null) => (n === null ? "Sin dato" : cantidad(n));

function avisosDeFila(f: Fila): string[] {
  const avisos: string[] = [];
  if (f.stock !== null && f.stock < 0) avisos.push("Stock negativo: revísalo en tu sistema");
  if (f.no_vino_en_ultima_carga) avisos.push(`No vino en la última carga: es del ${fecha(f.fecha_stock)}`);
  if (f.atrasado) avisos.push("Fecha atrasada");
  if (f.con_ventas_posteriores) avisos.push("Hay ventas posteriores a este stock");
  if (f.stock === null) avisos.push("Sin dato de stock");
  return avisos;
}

function columnas(conSucursal: boolean): ColumnaTabla<Fila>[] {
  return [
    { clave: "codigo", titulo: "Código", celda: (f) => <span className="cod">{f.codigo}</span>, encabezadoFila: true },
    { clave: "producto", titulo: "Producto", celda: (f) => f.descripcion || "Sin descripción" },
    ...(conSucursal ? [{ clave: "sucursal", titulo: "Sucursal", celda: (f: Fila) => f.sucursal }] : []),
    { clave: "stock", titulo: "Stock", celda: (f) => numero(f.stock), numerica: true },
    {
      clave: "reservado",
      titulo: "Reservado",
      celda: (f) => (
        <>
          {numero(f.reservado)}
          {f.reservado_fecha !== null && f.reservado_fecha !== f.fecha_stock && <span className="sec">del {fecha(f.reservado_fecha)}</span>}
        </>
      ),
      numerica: true,
    },
    { clave: "en_camino", titulo: "En camino", celda: (f) => cantidad(f.en_camino), numerica: true },
    { clave: "recibido", titulo: "Recibido después del stock", celda: (f) => (f.recibido_despues === null ? "—" : cantidad(f.recibido_despues)), numerica: true },
    { clave: "sale", titulo: "Sale en traslado", celda: (f) => cantidad(f.sale_en_traslado), numerica: true },
    { clave: "unidad", titulo: "Unidad", celda: (f) => f.unidad },
    { clave: "fecha", titulo: "Fecha del stock", celda: (f) => (f.fecha_stock === null ? "Sin dato" : fecha(f.fecha_stock)) },
    {
      clave: "avisos",
      titulo: "Avisos",
      celda: (f) => {
        const avisos = avisosDeFila(f);
        if (avisos.length === 0) return "—";
        return (
          <ul className="lista-limpia">
            {avisos.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        );
      },
    },
  ];
}

const COLUMNAS_DE_TOTALES: ColumnaTabla<TotalUnidad>[] = [
  { clave: "unidad", titulo: "Unidad", celda: (t) => t.unidad, encabezadoFila: true },
  { clave: "stock", titulo: "Stock", celda: (t) => numero(t.stock), numerica: true },
  {
    clave: "reservado",
    titulo: "Reservado",
    celda: (t) => (
      <>
        {numero(t.reservado)}
        {t.filas_con_reservado < t.filas && (
          <span className="sec">
            Reservado suma solo {cantidad(t.filas_con_reservado)} de {cantidad(t.filas)} filas que lo informan.
          </span>
        )}
      </>
    ),
    numerica: true,
  },
  { clave: "en_camino", titulo: "En camino", celda: (t) => cantidad(t.en_camino), numerica: true },
  // Sin ninguna foto en la unidad no hay desde cuándo contar lo recibido: falta el dato, no es 0.
  { clave: "recibido", titulo: "Recibido después del stock", celda: (t) => (t.stock === null ? "—" : cantidad(t.recibido_despues)), numerica: true },
  { clave: "sale", titulo: "Sale en traslado", celda: (t) => cantidad(t.sale_en_traslado), numerica: true },
];

function Resumen({ totales }: { totales: Totales }) {
  const conteos = [
    ["Productos distintos", totales.productos],
    ["Filas", totales.filas],
    ["En cero", totales.en_cero],
    ["Negativos", totales.negativos],
    ["Atrasadas", totales.atrasadas],
    ["Sin dato", totales.sin_dato],
  ] as const;
  // Las fechas son las de las filas atrasadas: sin ninguna no hay rango que decir.
  const rango = totales.fecha_min === null ? "" : ` (del ${fecha(totales.fecha_min)} al ${fecha(totales.fecha_max)})`;
  return (
    <>
      <dl className="conteos">
        {conteos.map(([nombre, n]) => (
          <div key={nombre}>
            <dt>{nombre}</dt>
            <dd>{cantidad(n)}</dd>
          </div>
        ))}
      </dl>
      <Tabla titulo="Totales por unidad" columnas={COLUMNAS_DE_TOTALES} filas={totales.por_unidad} clave={(t) => t.unidad} vacio="Sin datos" tarjetas />
      {(totales.atrasadas > 0 || totales.negativos > 0) && (
        <p className="sec sin-margen">
          {`Incluye ${cantidad(totales.atrasadas)} filas con fecha atrasada${rango} y ${cantidad(totales.negativos)} negativas.`}
        </p>
      )}
      {totales.sin_dato > 0 && <p className="sec sin-margen">{`${cantidad(totales.sin_dato)} filas sin dato de stock no están en la suma.`}</p>}
    </>
  );
}

/** Lo que la vista deja fuera, para que nadie crea que no existe. */
function NoMostrados({ datos }: { datos: Salida }) {
  const notas = [
    [datos.eliminados_con_stock, "productos eliminados con stock no se muestran."],
    [datos.productos_sin_datos, "productos no tienen ninguna venta ni stock cargado y no aparecen aquí."],
    [datos.en_sucursales_inactivas, "filas de sucursales inactivas no se muestran."],
  ] as const;
  return (
    <div className="mb">
      {notas.map(([n, texto]) =>
        n > 0 ? (
          <p key={texto} className="sec sin-margen">
            {`${cantidad(n)} ${texto}`}
          </p>
        ) : null,
      )}
    </div>
  );
}

function FormularioDeFiltros({ filtros, sucursales }: { filtros: Filtros; sucursales: readonly Sucursal[] }) {
  return (
    // La clave vuelve a montar el formulario al cambiar la dirección, para que los campos muestren lo filtrado. Sin campo del
    // cursor: cambiar un filtro vuelve al inicio.
    <form key={direccion(filtros)} className="filtros" method="get" action="/stock">
      <FiltroSucursales sucursales={sucursales} elegidas={filtros.sucursales} />
      <div className="campo">
        <label htmlFor="q">Código o nombre</label>
        {/* `pattern` cuenta las letras sin los espacios de los extremos, que la web recorta antes de pedir. */}
        <input id="q" name="q" type="search" minLength={2} pattern="\s*\S.*\S\s*" title="mínimo 2 letras" defaultValue={filtros.q} />
      </div>
      <fieldset>
        <legend className="oculto-visual">Situación</legend>
        {SITUACIONES.map(([valor, texto]) => (
          <label key={valor} className="check">
            <input type="checkbox" name="situacion" value={valor} defaultChecked={filtros.situacion.includes(valor)} />
            {texto}
          </label>
        ))}
      </fieldset>
      <div className="campo">
        <label htmlFor="orden">Ordenar por</label>
        <select id="orden" name="orden" defaultValue={filtros.orden || "codigo"}>
          {ORDENES.map(([valor, texto]) => (
            <option key={valor} value={valor}>
              {texto}
            </option>
          ))}
        </select>
      </div>
      <button className="btn" type="submit">
        Filtrar
      </button>
    </form>
  );
}

function Encabezado() {
  return (
    <div className="encabezado">
      <div>
        <h1>Stock</h1>
        <p className="sec sin-margen">Lo que informó tu sistema. Abasto lo muestra; los cambios se hacen allá.</p>
      </div>
    </div>
  );
}

const QUITAR_FILTROS = <Link href="/stock">Quitar filtros</Link>;

/** Stock: lo último que informó el sistema de la empresa. Solo lectura; filas, sumas y avisos los calcula la API. */
export default async function Stock({ searchParams }: { searchParams: Promise<Consulta> }) {
  const filtros = leerFiltros(await searchParams);
  const api = parametros(filtros);
  if (filtros.cursor) api.set("cursor", filtros.cursor);
  api.set("limite", FILAS_POR_PAGINA);
  // Al filtrar por sucursal la respuesta trae solo las elegidas: las opciones del selector son todas las visibles.
  const [r, todas, puedeCargar, verIntegraciones, rol] = await Promise.all([
    pedirDatos<Salida>(`/api/v1/stock?${api}`),
    filtros.sucursales.length > 0 ? pedirDatos<Frescura>("/api/v1/datos/frescura") : null,
    puedo("productos.editar"),
    puedo("empresa.ver"),
    rolActual(),
  ]);
  const conFiltros = filtros.sucursales.length > 0 || filtros.q !== "" || filtros.situacion.length > 0;
  // Nunca un resultado parcial: si falla cualquiera de las dos consultas no hay tabla ni totales.
  const fallo = !r.ok ? r.error : todas && !todas.ok ? todas.error : null;
  if (!r.ok || fallo) {
    // Los filtros quedan a mano para acotar la consulta, con las sucursales si se pueden traer.
    const opciones = todas ?? (await pedirDatos<Frescura>("/api/v1/datos/frescura"));
    return (
      <>
        <Encabezado />
        <FormularioDeFiltros filtros={filtros} sucursales={opciones.ok ? opciones.datos.sucursales : []} />
        {fallo && <Aviso variante="error">{textoDeError(fallo)}</Aviso>}
        {(conFiltros || filtros.cursor !== "") && <p>{QUITAR_FILTROS}</p>}
      </>
    );
  }
  const datos = r.datos;
  const visibles = todas?.ok ? todas.datos.sucursales : datos.frescura.sucursales;
  if (visibles.length === 0 && rol !== null && rolConSucursales(rol)) {
    return (
      <>
        <Encabezado />
        <p className="tarjeta">No tienes sucursales asignadas. Pídeselo a un Administrador.</p>
      </>
    );
  }
  const sinResultados = datos.totales.filas === 0;
  return (
    <>
      <Encabezado />
      <FechaDatos lineas={lineasDeStock(datos.frescura.sucursales)} />
      {datos.fecha_calculo && <p className="sec">{`Sugerencias usa el cálculo del ${fecha(datos.fecha_calculo)}; aquí ves la última carga.`}</p>}
      {/* Sin nada cargado el vacío de abajo ya dice qué falta: el aviso «sin stock» lo repetiría. */}
      <AvisoDatos
        avisos={datos.frescura.avisos.filter((a) => !SOLO_DE_VENTAS.has(a.codigo) && !(sinResultados && !conFiltros && a.codigo === "sin_stock"))}
        puedeCargar={puedeCargar}
        verIntegraciones={verIntegraciones}
      />
      {(!sinResultados || conFiltros) && <FormularioDeFiltros filtros={filtros} sucursales={visibles} />}
      {sinResultados ? (
        <div className="tarjeta mb">
          {conFiltros ? (
            <>
              <p>Ningún producto cumple estos filtros.</p>
              {QUITAR_FILTROS}
            </>
          ) : (
            <EstadoVacio
              titulo="Todavía no hay stock cargado."
              mensaje={
                puedeCargar
                  ? "Sube la planilla de stock con lo que tienes hoy en bodega: con eso sé qué te falta y qué te sobra."
                  : "Pide a quien carga los datos que suba el stock."
              }
              accion={puedeCargar ? { texto: "Subir mi stock", href: "/datos" } : undefined}
            />
          )}
        </div>
      ) : (
        <Resumen totales={datos.totales} />
      )}
      <NoMostrados datos={datos} />
      {!sinResultados && (
        <>
          <details className="ayuda mb">
            <summary>¿Qué es cada número?</summary>
            <p>{AYUDA}</p>
          </details>
          {/* En el celular cada producto es una tarjeta con sus cifras de a dos: diez filas una bajo otra no se alcanzan a leer. */}
          <div className="tarjetas-compactas">
          <Tabla
            titulo="Stock por producto"
            columnas={columnas(visibles.length > 1)}
            filas={datos.datos}
            clave={(f) => `${f.producto_id}:${f.sucursal_id}`}
            vacio="Ningún producto cumple estos filtros."
            tarjetas
          />
          </div>
          <Paginacion
            mostradas={datos.datos.length}
            total={datos.pagina.total ?? datos.totales.filas}
            siguiente={datos.pagina.siguiente_cursor ? direccion(filtros, datos.pagina.siguiente_cursor) : null}
            inicio={filtros.cursor ? direccion(filtros) : null}
          />
        </>
      )}
    </>
  );
}
