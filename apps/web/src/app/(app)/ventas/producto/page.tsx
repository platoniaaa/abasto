import type { Metadata } from "next";
import { ChevronLeft } from "lucide-react";
import Link from "next/link";

import type { components } from "../../../../api/esquema";
import { Aviso } from "../../../../componentes/Aviso";
import { AvisoDatos } from "../../../../componentes/app/AvisoDatos";
import {
  FechaDatos,
  lineasDeVentas,
} from "../../../../componentes/app/FechaDatos";
import { PieHistorial } from "../../../../componentes/app/PieHistorial";
import { type ColumnaTabla, Tabla } from "../../../../componentes/Tabla";
import { type Consulta, uno } from "../../../../lib/consulta";
import { pedirDatos, textoDeError } from "../../../../lib/datos_ver";
import {
  cantidad,
  diaEnSantiago,
  fecha,
  mesLargo,
} from "../../../../lib/formato";
import { puedo } from "../../../../lib/rol";
import {
  AvisosDeVentas,
  avisosDeVentas,
  devoluciones,
  direccion,
  leerFiltros,
  parametros,
  textoDelMesEnCurso,
  Totales,
} from "../comun";

export const metadata: Metadata = { title: "Ventas de un producto" };

type Salida = components["schemas"]["VentaProductoSalida"];
type Fila = components["schemas"]["FilaVentaProducto"];

const SIN_VENTAS = "Este producto no tiene ventas cargadas en el período.";

const COLUMNAS: ColumnaTabla<Fila>[] = [
  {
    clave: "fecha",
    titulo: "Fecha o mes",
    celda: (f) =>
      f.granularidad === "mes"
        ? `${mesLargo(f.fecha)}, informado por mes`
        : fecha(f.fecha),
    encabezadoFila: true,
  },
  {
    clave: "sucursal",
    titulo: "Sucursal",
    celda: (f) => (
      <>
        {f.sucursal}
        {f.sucursal_inactiva && <span className="sec">Sucursal inactiva</span>}
      </>
    ),
  },
  {
    clave: "netas",
    titulo: "Unidades netas",
    celda: (f) => cantidad(f.netas),
    numerica: true,
  },
  {
    clave: "devoluciones",
    titulo: "Devoluciones",
    celda: (f) => devoluciones(f.devoluciones),
    numerica: true,
  },
  {
    clave: "cargado",
    titulo: "Cargado el",
    celda: (f) => fecha(diaEnSantiago(f.cargado_en)),
  },
];

/** Las ventas de un producto por día (o por mes, si así se informó) y sucursal, con el período y las sucursales de la lista. */
export default async function VentasDeProducto({
  searchParams,
}: {
  searchParams: Promise<Consulta>;
}) {
  const consulta = await searchParams;
  const filtros = leerFiltros(consulta);
  // A la API van solo el producto, el período y las sucursales; la búsqueda y el orden son para volver a la lista como estaba.
  const api = new URLSearchParams([
    ["producto_id", uno(consulta.producto_id)],
    ...parametros({ ...filtros, q: "", orden: "" }),
  ]);
  const [r, puedeCargar, verIntegraciones] = await Promise.all([
    pedirDatos<Salida>(`/api/v1/ventas/producto?${api}`),
    puedo("productos.editar"),
    puedo("empresa.ver"),
  ]);
  const volver = (
    <Link className="volver" href={direccion(filtros)}>
      <ChevronLeft size={20} strokeWidth={1.75} aria-hidden="true" />
      Ventas
    </Link>
  );
  if (!r.ok) {
    return (
      <>
        {volver}
        <Aviso variante="error">{textoDeError(r.error)}</Aviso>
      </>
    );
  }
  const datos = r.datos;
  const { historial } = datos;
  // El corte del plan es un día 1: el período queda fuera si su último mes es anterior.
  const fueraDelPlan =
    historial.desde !== null &&
    filtros.mesHasta !== "" &&
    filtros.mesHasta < historial.desde.slice(0, 7);
  const sinTabla = fueraDelPlan || datos.filas.length === 0;
  const total = {
    unidad: datos.unidad,
    netas: datos.netas,
    devoluciones: datos.devoluciones,
    devoluciones_solo_diarias: datos.devoluciones_solo_diarias,
  };
  return (
    <>
      {volver}
      <div className="encabezado">
        <div>
          <h1>{datos.descripcion || "Sin descripción"}</h1>
          <ul className="meta">
            <li>
              <span className="cod">{datos.codigo}</span>
            </li>
            <li>{datos.unidad}</li>
            {datos.eliminado && (
              <li>
                <span className="chip gris">Producto eliminado</span>
              </li>
            )}
          </ul>
        </div>
      </div>
      <FechaDatos lineas={lineasDeVentas(datos.frescura.sucursales)} />
      <AvisoDatos
        avisos={avisosDeVentas(datos.frescura.avisos)}
        puedeCargar={puedeCargar}
        verIntegraciones={verIntegraciones}
      />
      {!fueraDelPlan && (
        <AvisosDeVentas
          enCurso={textoDelMesEnCurso(datos)}
          huecos={datos.huecos}
          hayMensuales={datos.filas.some((f) => f.granularidad === "mes")}
        />
      )}
      {sinTabla ? (
        <p className="tarjeta">{fueraDelPlan ? historial.texto : SIN_VENTAS}</p>
      ) : (
        <>
          <Totales
            totales={[total]}
            recorte={historial.recortado ? historial.texto : null}
          />
          <Tabla
            titulo="Ventas del producto"
            columnas={COLUMNAS}
            filas={datos.filas}
            clave={(f) => `${f.fecha}:${f.sucursal_id}:${f.granularidad}`}
            vacio={SIN_VENTAS}
            tarjetas
          />
          <p className="sec">
            Solo aparecen los días con ventas de este producto.
          </p>
        </>
      )}
      {historial.desde && <PieHistorial />}
    </>
  );
}
