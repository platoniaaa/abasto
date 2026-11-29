import type { Metadata } from "next";
import Link from "next/link";

import type { components } from "../../../api/esquema";
import { Aviso } from "../../../componentes/Aviso";
import { AvisoDatos } from "../../../componentes/app/AvisoDatos";
import { EstadoVacio as VacioAbastin } from "../../../componentes/EstadoVacio";
import {
  FechaDatos,
  lineasDeVentas,
} from "../../../componentes/app/FechaDatos";
import { FiltroSucursales } from "../../../componentes/app/FiltroSucursales";
import { Paginacion } from "../../../componentes/app/Paginacion";
import { PieHistorial } from "../../../componentes/app/PieHistorial";
import { type ColumnaTabla, Tabla } from "../../../componentes/Tabla";
import type { Consulta } from "../../../lib/consulta";
import { pedirDatos, textoDeError } from "../../../lib/datos_ver";
import { cantidad, fecha, mesLargo } from "../../../lib/formato";
import { rolConSucursales } from "../../../lib/permisos";
import { puedo, rolActual } from "../../../lib/rol";
import {
  AvisosDeVentas,
  textoDelMesEnCurso,
  avisosDeVentas,
  devoluciones,
  direccion,
  type Filtros,
  leerFiltros,
  netas,
  parametros,
  Totales,
} from "./comun";

type Salida = components["schemas"]["VentasSalida"];
type Fila = components["schemas"]["FilaVentas"];
type Resumen = components["schemas"]["ResumenMes"];
type Frescura = components["schemas"]["Frescura"];
type Sucursal = components["schemas"]["FrescuraSucursal"];

export const metadata: Metadata = { title: "Ventas" };

const FILAS_POR_PAGINA = "50";
const ORDEN_POR_DEFECTO = "-netas";
const ORDENES = [
  [ORDEN_POR_DEFECTO, "Total neto"],
  ["codigo", "Código"],
  ["descripcion", "Nombre"],
] as const;
/** El campo `month`, en los navegadores que no lo traen, es de texto: el patrón pide lo que entiende la API. */
const PATRON_DE_MES = "[0-9]{4}-(0[1-9]|1[0-2])";
const LIMITE =
  "Abasto no puede saber si un archivo traía todos los productos. Un 0 significa que no hay ventas de ese producto en lo cargado.";

const COLUMNAS_DEL_RESUMEN: ColumnaTabla<Resumen>[] = [
  {
    clave: "mes",
    titulo: "Mes",
    celda: (r) => mesLargo(r.mes),
    encabezadoFila: true,
  },
  {
    clave: "sucursal",
    titulo: "Sucursal",
    celda: (r) => (
      <>
        {r.sucursal}
        {r.sucursal_inactiva && <span className="sec">Sucursal inactiva</span>}
      </>
    ),
  },
  { clave: "unidad", titulo: "Unidad", celda: (r) => r.unidad ?? "—" },
  {
    clave: "netas",
    titulo: "Unidades netas",
    celda: (r) => netas(r.netas),
    numerica: true,
  },
  {
    clave: "devoluciones",
    titulo: "Devoluciones informadas",
    // Sin ventas cargadas ese mes no hay neto ni devoluciones; con neto y sin devoluciones, el mes llegó informado en neto.
    celda: (r) =>
      r.netas === null
        ? "Sin datos"
        : devoluciones(r.devoluciones, r.devoluciones_solo_diarias),
    numerica: true,
  },
  {
    clave: "estado",
    titulo: "Estado",
    // El mes sin cerrar se marca con insignia; el completo es lo normal y va en texto.
    celda: (r) => (r.incompleto ? <span className="chip amarillo">Incompleto</span> : <span className="sin-dato">Completo</span>),
  },
];

/** Una columna por mes, en el orden en que los manda la API. El código lleva al detalle del producto. */
function columnasPorProducto(
  meses: readonly string[],
  detalle: (producto: string) => string,
): ColumnaTabla<Fila>[] {
  return [
    {
      clave: "codigo",
      titulo: "Código",
      celda: (f) => (
        <Link className="cod" href={detalle(f.producto_id)}>
          {f.codigo}
        </Link>
      ),
      encabezadoFila: true,
    },
    {
      clave: "producto",
      titulo: "Producto",
      celda: (f) => (
        <>
          {f.descripcion || "Sin descripción"}
          {f.eliminado && <span className="sec">Producto eliminado</span>}
        </>
      ),
    },
    { clave: "unidad", titulo: "Unidad", celda: (f) => f.unidad },
    ...meses.map((mes): ColumnaTabla<Fila> => ({
      clave: mes,
      titulo: mesLargo(mes),
      celda: (f) => {
        const c = f.meses.find((m) => m.mes === mes);
        return (
          <>
            {netas(c?.netas ?? null)}
            {c?.incompleto && <span className="sec">incompleto</span>}
          </>
        );
      },
      numerica: true,
    })),
    {
      clave: "total",
      titulo: "Total neto",
      celda: (f) => cantidad(f.netas),
      numerica: true,
    },
    {
      clave: "devoluciones",
      titulo: "Devoluciones",
      celda: (f) => devoluciones(f.devoluciones, f.devoluciones_solo_diarias),
      numerica: true,
    },
  ];
}

function FormularioDeFiltros({
  filtros,
  sucursales,
  periodo,
}: {
  filtros: Filtros;
  sucursales: readonly Sucursal[];
  periodo: readonly [string, string];
}) {
  const meses = [
    ["mes_desde", "Desde mes", periodo[0]],
    ["mes_hasta", "Hasta mes", periodo[1]],
  ] as const;
  return (
    // La clave vuelve a montar el formulario al cambiar la dirección, para que los campos muestren lo filtrado. Sin campo del
    // cursor: cambiar un filtro vuelve al inicio.
    <form
      key={direccion(filtros)}
      className="filtros"
      method="get"
      action="/ventas"
    >
      {meses.map(([nombre, rotulo, valor]) => (
        <div key={nombre} className="campo">
          <label htmlFor={nombre}>{rotulo}</label>
          <input
            id={nombre}
            name={nombre}
            type="month"
            pattern={PATRON_DE_MES}
            title="AAAA-MM"
            defaultValue={valor}
          />
        </div>
      ))}
      <FiltroSucursales sucursales={sucursales} elegidas={filtros.sucursales} />
      <div className="campo">
        <label htmlFor="q">Código o nombre</label>
        {/* `pattern` cuenta las letras sin los espacios de los extremos, que la web recorta antes de pedir. */}
        <input
          id="q"
          name="q"
          type="search"
          minLength={2}
          pattern="\s*\S.*\S\s*"
          title="mínimo 2 letras"
          defaultValue={filtros.q}
        />
      </div>
      <div className="campo">
        <label htmlFor="orden">Ordenar por</label>
        <select
          id="orden"
          name="orden"
          defaultValue={filtros.orden || ORDEN_POR_DEFECTO}
        >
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
        <h1>Ventas</h1>
        <p className="sec sin-margen">
          Unidades vendidas según tus archivos o tu sistema. No incluye montos
          en pesos.
        </p>
      </div>
    </div>
  );
}

const QUITAR_FILTROS = <Link href="/ventas">Quitar filtros</Link>;

/** Por qué no hay nada que mostrar dentro de lo que el plan deja ver. */
function EstadoVacio({
  datos,
  filtros,
  puedeCargar,
}: {
  datos: Salida;
  filtros: Filtros;
  puedeCargar: boolean;
}) {
  const {
    historial,
    datos_desde: min,
    datos_hasta: max,
    periodo_hasta: hasta,
  } = datos;
  // Lo anterior al corte del plan no se muestra: tampoco se afirma que ahí no haya ventas.
  const desde =
    historial.desde !== null && historial.desde > datos.periodo_desde
      ? historial.desde
      : datos.periodo_desde;
  const sinVentasEntre = `No hay ventas cargadas entre ${fecha(desde)} y ${fecha(hasta)}.`;
  if (min === null || max === null) {
    // Hay ventas, pero anteriores a lo que muestra el plan.
    if (datos.frescura.sucursales.some((s) => s.ventas_hasta !== null))
      return <p className="sin-margen">{sinVentasEntre}</p>;
    return (
      <VacioAbastin
        titulo="Todavía no hay ventas cargadas."
        mensaje={
          puedeCargar
            ? "Sube tus ventas en Excel o CSV, como las saques de tu sistema o de tu planilla. Con ellas calculo cuánto vendes de cada producto."
            : "Pide a quien carga los datos que suba las ventas."
        }
        accion={puedeCargar ? { texto: "Subir mis ventas", href: "/datos" } : undefined}
      />
    );
  }
  // Con una búsqueda, solo se culpa al período si queda fuera de las fechas con datos.
  if (!filtros.q || hasta < min || desde > max) {
    return (
      <p className="sin-margen">{`${sinVentasEntre} Tus datos van del ${fecha(min)} al ${fecha(max)}.`}</p>
    );
  }
  return (
    <>
      <p>Ningún producto cumple estos filtros.</p>
      {QUITAR_FILTROS}
    </>
  );
}

/** Ventas: las unidades vendidas por producto y mes. Solo lectura; filas, sumas, huecos y marcas los calcula la API. */
export default async function Ventas({
  searchParams,
}: {
  searchParams: Promise<Consulta>;
}) {
  const filtros = leerFiltros(await searchParams);
  const api = parametros(filtros);
  if (filtros.cursor) api.set("cursor", filtros.cursor);
  api.set("limite", FILAS_POR_PAGINA);
  // Al filtrar por sucursal la respuesta trae solo las elegidas: las opciones del selector son todas las visibles.
  const [r, todas, puedeCargar, verIntegraciones, rol] = await Promise.all([
    pedirDatos<Salida>(`/api/v1/ventas?${api}`),
    filtros.sucursales.length > 0
      ? pedirDatos<Frescura>("/api/v1/datos/frescura")
      : null,
    puedo("productos.editar"),
    puedo("empresa.ver"),
    rolActual(),
  ]);
  const conFiltros =
    filtros.mesDesde !== "" ||
    filtros.mesHasta !== "" ||
    filtros.sucursales.length > 0 ||
    filtros.q !== "";
  // Nunca un resultado parcial: si falla cualquiera de las dos consultas no hay tabla ni totales.
  const fallo = !r.ok ? r.error : todas && !todas.ok ? todas.error : null;
  if (!r.ok || fallo) {
    // Los filtros quedan a mano para acotar la consulta, con las sucursales si se pueden traer.
    const opciones =
      todas ?? (await pedirDatos<Frescura>("/api/v1/datos/frescura"));
    return (
      <>
        <Encabezado />
        <FormularioDeFiltros
          filtros={filtros}
          sucursales={opciones.ok ? opciones.datos.sucursales : []}
          periodo={[filtros.mesDesde, filtros.mesHasta]}
        />
        {fallo && <Aviso variante="error">{textoDeError(fallo)}</Aviso>}
        {(conFiltros || filtros.cursor !== "") && <p>{QUITAR_FILTROS}</p>}
      </>
    );
  }
  const datos = r.datos;
  const visibles = todas?.ok
    ? todas.datos.sucursales
    : datos.frescura.sucursales;
  const { historial } = datos;
  // Una sucursal inactiva con ventas suma aunque no quede ninguna activa: solo sin nada que mostrar se habla de asignaciones.
  if (
    visibles.length === 0 &&
    datos.totales.length === 0 &&
    rol !== null &&
    rolConSucursales(rol)
  ) {
    return (
      <>
        <Encabezado />
        <p className="tarjeta">
          No tienes sucursales asignadas. Pídeselo a un Administrador.
        </p>
      </>
    );
  }
  const fueraDelPlan =
    historial.desde !== null && datos.periodo_hasta < historial.desde;
  const hayResultados = !fueraDelPlan && datos.totales.length > 0;
  // Sin ninguna venta cargada y sin filtros puestos no hay nada que filtrar.
  const sinNada =
    !hayResultados &&
    !conFiltros &&
    datos.datos_desde === null &&
    !datos.frescura.sucursales.some((s) => s.ventas_hasta !== null);
  const periodo = [
    datos.periodo_desde.slice(0, 7),
    datos.periodo_hasta.slice(0, 7),
  ] as const;
  const primera = datos.datos[0];
  const meses = primera
    ? primera.meses.map((m) => m.mes)
    : [...new Set(datos.resumen.map((m) => m.mes))];
  // El detalle lleva el período que se está viendo, aunque no se haya elegido.
  const detalle = (producto: string) => {
    const vistos = parametros({
      ...filtros,
      mesDesde: periodo[0],
      mesHasta: periodo[1],
    });
    return `/ventas/producto?${new URLSearchParams([["producto_id", producto], ...vistos])}`;
  };
  return (
    <>
      <Encabezado />
      <FechaDatos lineas={lineasDeVentas(datos.frescura.sucursales)} />
      {datos.datos_desde && (
        <p className="sec">{`Ventas cargadas desde el ${fecha(datos.datos_desde)}.`}</p>
      )}
      <AvisoDatos
        // Sin ninguna venta, el vacío de abajo ya dice qué falta: el aviso «sin ventas» lo repetiría.
        avisos={avisosDeVentas(datos.frescura.avisos).filter((a) => !(sinNada && a.codigo === "sin_ventas"))}
        puedeCargar={puedeCargar}
        verIntegraciones={verIntegraciones}
      />
      {!fueraDelPlan && (
        <AvisosDeVentas
          enCurso={textoDelMesEnCurso(datos)}
          huecos={datos.huecos}
          hayMensuales={datos.hay_mensuales}
        />
      )}
      {!sinNada && (
        <FormularioDeFiltros
          filtros={filtros}
          sucursales={visibles}
          periodo={periodo}
        />
      )}
      {datos.aviso_periodo && (
        <p className="tarjeta" role="status">
          {datos.aviso_periodo}
        </p>
      )}
      {hayResultados ? (
        <>
          <Totales
            totales={datos.totales}
            recorte={historial.recortado ? historial.texto : null}
          />
          <Tabla
            titulo="Resumen por mes"
            columnas={COLUMNAS_DEL_RESUMEN}
            filas={datos.resumen}
            clave={(m) => `${m.mes}:${m.sucursal_id}:${m.unidad}`}
            vacio="Sin datos"
            tarjetas
          />
          <p className="sec">{LIMITE}</p>
          <div className="tarjetas-compactas">
          <Tabla
            titulo="Por producto"
            columnas={columnasPorProducto(meses, detalle)}
            filas={datos.datos}
            clave={(f) => f.producto_id}
            vacio="Ningún producto cumple estos filtros."
            tarjetas
          />
          </div>
          <Paginacion
            mostradas={datos.datos.length}
            total={datos.pagina.total ?? datos.datos.length}
            siguiente={
              datos.pagina.siguiente_cursor
                ? direccion(filtros, datos.pagina.siguiente_cursor)
                : null
            }
            inicio={filtros.cursor ? direccion(filtros) : null}
          />
        </>
      ) : (
        <div className="tarjeta mb">
          {fueraDelPlan ? (
            <p className="sin-margen">{historial.texto}</p>
          ) : (
            <EstadoVacio
              datos={datos}
              filtros={filtros}
              puedeCargar={puedeCargar}
            />
          )}
        </div>
      )}
      {historial.desde && <PieHistorial />}
    </>
  );
}
