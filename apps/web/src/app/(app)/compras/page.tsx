import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import type { components } from "../../../api/esquema";
import { Aviso } from "../../../componentes/Aviso";
import { EstadoVacio as VacioAbastin } from "../../../componentes/EstadoVacio";
import { Paginacion } from "../../../componentes/app/Paginacion";
import { PieHistorial } from "../../../componentes/app/PieHistorial";
import { type ColumnaTabla, Tabla } from "../../../componentes/Tabla";
import type { Consulta } from "../../../lib/consulta";
import { pedirDatos, textoDeError } from "../../../lib/datos_ver";
import { clp } from "../../../lib/flujo";
import { cantidad, diaEnSantiago, fecha, hora24 } from "../../../lib/formato";
import { rolConSucursales } from "../../../lib/permisos";
import { rolActual } from "../../../lib/rol";
import { direccion, type Filtros, FormularioDeFiltros, leerFiltros, parametros, Pestanas, type Vista } from "./comun";

export const metadata: Metadata = { title: "Compras" };

type Esquemas = components["schemas"];
type Ordenes = Esquemas["ComprasSalida"];
type Orden = Esquemas["FilaCompra"];
type Lineas = Esquemas["ComprasLineasSalida"];
type Linea = Esquemas["FilaCompraLinea"];
type TotalUnidad = Esquemas["TotalUnidadCompra"];
type Recepciones = Esquemas["RecepcionesSalida"];
type Recepcion = Esquemas["FilaRecepcion"];
type Frescura = Esquemas["Frescura"];
type Proveedor = { id: string; nombre: string };

const FILAS_POR_PAGINA = "50";
const RUTAS: Record<Vista, string> = { ordenes: "/api/v1/compras", productos: "/api/v1/compras/lineas", recepciones: "/api/v1/recepciones" };
const ALCANCE = "Aquí ves solo lo que pediste y recibiste en Abasto. Las compras hechas por fuera no aparecen.";
const AYUDA_MONTO =
  "El monto es una estimación sin IVA con los costos que tenía cada orden al armarse, e incluye lo cancelado. No es lo facturado ni lo pagado.";
const AYUDA_CANCELADO = "Cancelado incluye saldos que se cerraron solos al recibir al menos el 95 % de la línea.";

/** Un monto que suma líneas sin costo y quedó en 0 no es $0: falta el dato. */
const monto = (n: number, sinCosto: number) => (n === 0 && sinCosto > 0 ? "Sin costo" : clp(n));

function avisosDeOrden(o: Orden) {
  const avisos = [...(o.es_atrasada ? ["Atrasada"] : []), ...(o.lineas_sin_costo > 0 ? [`${cantidad(o.lineas_sin_costo)} productos sin costo`] : [])];
  if (avisos.length === 0) return "—";
  return (
    <ul className="lista-limpia">
      {avisos.map((a) => (
        <li key={a}>{a}</li>
      ))}
    </ul>
  );
}

const COLUMNAS_DE_ORDENES: ColumnaTabla<Orden>[] = [
  { clave: "numero", titulo: "N°", celda: (o) => <Link href={`/ordenes/${o.orden_id}`}>{o.numero}</Link>, encabezadoFila: true },
  { clave: "fecha", titulo: "Enviada el", celda: (o) => fecha(o.fecha) },
  { clave: "proveedor", titulo: "Proveedor", celda: (o) => o.proveedor },
  { clave: "sucursal", titulo: "Sucursal de destino", celda: (o) => o.sucursal },
  { clave: "estado", titulo: "Estado", celda: (o) => o.estado_texto },
  { clave: "lineas", titulo: "Productos", celda: (o) => cantidad(o.lineas), numerica: true },
  { clave: "monto", titulo: "Monto pedido estimado (neto)", celda: (o) => monto(o.monto_estimado_clp, o.lineas_sin_costo), numerica: true },
  { clave: "confirmada", titulo: "Confirmada por el proveedor", celda: (o) => fecha(o.entrega_confirmada) },
  { clave: "cerrada", titulo: "Cerrada el", celda: (o) => (o.cerrada_en === null ? "—" : fecha(diaEnSantiago(o.cerrada_en))) },
  { clave: "avisos", titulo: "Aviso", celda: avisosDeOrden },
];

/** Lo recibido y, si pasó de lo pedido, cuánto de más: en esa línea Pedido no es Recibido + Cancelado + Pendiente. */
function recibido(total: number, deMas: number) {
  return (
    <>
      {cantidad(total)}
      {deMas > 0 && <span className="sec">{`Recibido de más: ${cantidad(deMas)}`}</span>}
    </>
  );
}

const COLUMNAS_DE_LINEAS: ColumnaTabla<Linea>[] = [
  { clave: "codigo", titulo: "Código", celda: (l) => <span className="cod">{l.codigo}</span>, encabezadoFila: true },
  { clave: "producto", titulo: "Producto", celda: (l) => l.descripcion || "Sin descripción" },
  { clave: "numero", titulo: "N° OC", celda: (l) => l.numero },
  { clave: "fecha", titulo: "Enviada el", celda: (l) => fecha(l.fecha) },
  { clave: "proveedor", titulo: "Proveedor", celda: (l) => l.proveedor },
  { clave: "sucursal", titulo: "Sucursal", celda: (l) => l.sucursal },
  { clave: "unidad", titulo: "Unidad", celda: (l) => l.unidad },
  { clave: "pedido", titulo: "Pedido", celda: (l) => cantidad(l.pedido), numerica: true },
  { clave: "recibido", titulo: "Recibido", celda: (l) => recibido(l.recibido, l.recibido_de_mas), numerica: true },
  { clave: "cancelado", titulo: "Cancelado", celda: (l) => cantidad(l.cancelado), numerica: true },
  { clave: "pendiente", titulo: "Pendiente", celda: (l) => cantidad(l.pendiente), numerica: true },
  // El costo unitario va con sus decimales: redondeado a pesos no cuadraría con el monto de la línea.
  {
    clave: "costo",
    titulo: "Costo unitario de la orden",
    celda: (l) => (l.costo_unitario_clp === null ? "Sin costo" : `$${cantidad(l.costo_unitario_clp)}`),
    numerica: true,
  },
  { clave: "monto", titulo: "Monto estimado", celda: (l) => (l.monto_estimado_clp === null ? "Sin costo" : clp(l.monto_estimado_clp)), numerica: true },
];

const COLUMNAS_DE_TOTALES: ColumnaTabla<TotalUnidad>[] = [
  { clave: "unidad", titulo: "Unidad", celda: (t) => t.unidad, encabezadoFila: true },
  { clave: "pedido", titulo: "Pedido", celda: (t) => cantidad(t.pedido), numerica: true },
  { clave: "recibido", titulo: "Recibido", celda: (t) => recibido(t.recibido, t.recibido_de_mas), numerica: true },
  { clave: "cancelado", titulo: "Cancelado", celda: (t) => cantidad(t.cancelado), numerica: true },
  { clave: "pendiente", titulo: "Pendiente", celda: (t) => cantidad(t.pendiente), numerica: true },
];

const COLUMNAS_DE_RECEPCIONES: ColumnaTabla<Recepcion>[] = [
  { clave: "fecha", titulo: "Fecha", celda: (r) => fecha(r.fecha), encabezadoFila: true },
  { clave: "documento", titulo: "N° documento", celda: (r) => r.numero_documento || "Sin número" },
  { clave: "numero", titulo: "N° OC", celda: (r) => r.numero_oc },
  { clave: "proveedor", titulo: "Proveedor", celda: (r) => r.proveedor },
  { clave: "sucursal", titulo: "Sucursal", celda: (r) => r.sucursal },
  { clave: "persona", titulo: "Registrada por", celda: (r) => r.registrada_por ?? "—" },
  { clave: "productos", titulo: "Productos recibidos", celda: (r) => cantidad(r.productos), numerica: true },
];

/** Una línea por producto que calza con la búsqueda: las cantidades de productos distintos no se suman. */
function porCoincidencia(r: Recepcion, texto: (c: Recepcion["coincidencias"][number]) => string) {
  return (
    <ul className="lista-limpia">
      {r.coincidencias.map((c) => (
        <li key={c.producto_id}>{texto(c)}</li>
      ))}
    </ul>
  );
}

const COLUMNAS_DE_LO_BUSCADO: ColumnaTabla<Recepcion>[] = [
  { clave: "recibida", titulo: "Cantidad recibida", celda: (r) => porCoincidencia(r, (c) => `${c.codigo}: ${cantidad(c.cantidad)}`), numerica: true },
  { clave: "unidad", titulo: "Unidad", celda: (r) => porCoincidencia(r, (c) => c.unidad) },
];

function Conteos({ conteos }: { conteos: readonly (readonly [string, string])[] }) {
  return (
    <dl className="conteos">
      {conteos.map(([nombre, valor]) => (
        <div key={nombre}>
          <dt>{nombre}</dt>
          <dd>{valor}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Lo que acompaña a un monto: lo que quedó fuera de la suma y qué es esa estimación. */
function SobreElMonto({ sinCosto }: { sinCosto: number }) {
  return (
    <>
      {sinCosto > 0 && <p className="sec sin-margen">{`${cantidad(sinCosto)} líneas sin costo no suman en el monto.`}</p>}
      <details className="ayuda mb">
        <summary>¿Qué es cada número?</summary>
        <p>{AYUDA_MONTO}</p>
        <p>{AYUDA_CANCELADO}</p>
      </details>
    </>
  );
}

type Respuesta = { vista: "ordenes"; datos: Ordenes } | { vista: "productos"; datos: Lineas } | { vista: "recepciones"; datos: Recepciones };

function Resultados({ respuesta, conBusqueda }: { respuesta: Respuesta; conBusqueda: boolean }): ReactNode {
  if (respuesta.vista === "ordenes") {
    const { totales, datos } = respuesta.datos;
    return (
      <>
        <Conteos
          conteos={[
            ["Órdenes", cantidad(totales.ordenes)],
            ["Monto pedido estimado (neto)", monto(totales.monto_estimado_clp, totales.lineas_sin_costo)],
          ]}
        />
        <SobreElMonto sinCosto={totales.lineas_sin_costo} />
        <Tabla titulo="Órdenes" columnas={COLUMNAS_DE_ORDENES} filas={datos} clave={(o) => o.orden_id} vacio="Ninguna compra cumple estos filtros." tarjetas />
      </>
    );
  }
  if (respuesta.vista === "productos") {
    const { totales, datos, monto_estimado_clp: total, lineas_sin_costo: sinCosto } = respuesta.datos;
    return (
      <>
        <Tabla titulo="Totales por unidad" columnas={COLUMNAS_DE_TOTALES} filas={totales} clave={(t) => t.unidad} vacio="Sin datos" tarjetas />
        <Conteos conteos={[["Monto estimado", monto(total, sinCosto)]]} />
        <SobreElMonto sinCosto={sinCosto} />
        <Tabla titulo="Productos pedidos" columnas={COLUMNAS_DE_LINEAS} filas={datos} clave={(l) => l.linea_id} vacio="Ninguna compra cumple estos filtros." tarjetas />
      </>
    );
  }
  const { total_recepciones: total, datos } = respuesta.datos;
  return (
    <>
      <Conteos conteos={[["Recepciones", cantidad(total)]]} />
      <Tabla
        titulo="Recepciones"
        columnas={conBusqueda ? [...COLUMNAS_DE_RECEPCIONES, ...COLUMNAS_DE_LO_BUSCADO] : COLUMNAS_DE_RECEPCIONES}
        filas={datos}
        clave={(r) => r.recepcion_id}
        vacio="Ninguna compra cumple estos filtros."
        tarjetas
      />
    </>
  );
}

/** El título, de cuándo es lo que se ve (si la consulta respondió) y lo que la vista no incluye. */
function Encabezado({ consultado }: { consultado?: string }) {
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Compras hechas en Abasto</h1>
          {consultado && <p className="sin-margen">{`Datos de Abasto al ${fecha(diaEnSantiago(consultado))} a las ${hora24(consultado)}.`}</p>}
        </div>
      </div>
      <Aviso variante="info">{ALCANCE}</Aviso>
    </>
  );
}

function quitarFiltros(filtros: Filtros) {
  const sinFiltros = { ...filtros, fechaDesde: "", fechaHasta: "", proveedores: [], sucursales: [], estados: [], q: "" };
  return <Link href={direccion(sinFiltros)}>Quitar filtros</Link>;
}

/** Por qué no hay nada que mostrar. */
function EstadoVacio({ filtros, conFiltros }: { filtros: Filtros; conFiltros: boolean }) {
  if (conFiltros) {
    return (
      <>
        <p>Ninguna compra cumple estos filtros.</p>
        {quitarFiltros(filtros)}
      </>
    );
  }
  if (filtros.vista === "recepciones") {
    return (
      <VacioAbastin
        titulo="Todavía no hay recepciones registradas."
        mensaje="Cuando llegue un pedido, anótalo en su orden de compra y aquí verás lo que recibiste."
      />
    );
  }
  return (
    <VacioAbastin
      titulo="Todavía no hay compras enviadas desde Abasto."
      mensaje="Aquí ves lo que pediste y recibiste con Abasto. Se llena cuando envías tu primera orden de compra."
      accion={{ texto: "Ir a Órdenes de compra", href: "/ordenes" }}
    />
  );
}

/** Compras: lo pedido y recibido en Abasto. Solo lectura; filas, sumas y conteos los calcula la API. */
export default async function Compras({ searchParams }: { searchParams: Promise<Consulta> }) {
  const filtros = leerFiltros(await searchParams);
  const api = parametros(filtros);
  if (filtros.cursor) api.set("cursor", filtros.cursor);
  api.set("limite", FILAS_POR_PAGINA);
  // Las respuestas de Compras no traen la lista de sucursales ni la de proveedores: son las opciones de los filtros.
  const [r, frescura, proveedores, rol] = await Promise.all([
    pedirDatos<Ordenes | Lineas | Recepciones>(`${RUTAS[filtros.vista]}?${api}`),
    pedirDatos<Frescura>("/api/v1/datos/frescura"),
    pedirDatos<Proveedor[]>("/api/v1/proveedores"),
    rolActual(),
  ]);
  const conFiltros =
    [filtros.fechaDesde, filtros.fechaHasta, filtros.q].some((v) => v !== "") ||
    filtros.proveedores.length > 0 ||
    filtros.sucursales.length > 0 ||
    (filtros.vista !== "recepciones" && filtros.estados.length > 0);
  const sucursales = frescura.ok ? frescura.datos.sucursales : [];
  const formulario = <FormularioDeFiltros filtros={filtros} sucursales={sucursales} proveedores={proveedores.ok ? proveedores.datos : []} />;
  // Nunca un resultado parcial: si falla cualquiera de las consultas no hay tabla ni totales.
  const fallo = !r.ok ? r.error : !frescura.ok ? frescura.error : !proveedores.ok ? proveedores.error : null;
  if (!r.ok || fallo) {
    return (
      <>
        <Encabezado />
        <Pestanas filtros={filtros} />
        {formulario}
        {fallo && <Aviso variante="error">{textoDeError(fallo)}</Aviso>}
        {(conFiltros || filtros.cursor !== "") && <p>{quitarFiltros(filtros)}</p>}
      </>
    );
  }
  // La ruta pedida según la pestaña decide la forma de la respuesta.
  const respuesta = { vista: filtros.vista, datos: r.datos } as Respuesta;
  const { historial, pagina, datos, consultado_en: consultado } = r.datos;
  const total = pagina.total ?? datos.length;
  if (sucursales.length === 0 && total === 0 && rol !== null && rolConSucursales(rol)) {
    return (
      <>
        <Encabezado consultado={consultado} />
        <p className="tarjeta">No tienes sucursales asignadas. Pídeselo a un Administrador.</p>
      </>
    );
  }
  const sinEnviar = respuesta.vista === "ordenes" ? respuesta.datos.sin_enviar : 0;
  const antesDelCorte = historial.desde !== null && filtros.fechaHasta !== "" && filtros.fechaHasta < historial.desde;
  // Las órdenes abiertas se ven siempre, también en un período anterior al corte: con ellas a la vista no se dice que el período
  // está fuera de lo que muestra el plan, sino qué incluye.
  const textoDelHistorial =
    antesDelCorte && total > 0 ? `Incluye las órdenes abiertas y las cerradas desde el ${fecha(historial.desde)}. No es el total de un período.` : historial.texto;
  return (
    <>
      <Encabezado consultado={consultado} />
      <Pestanas filtros={filtros} />
      {sinEnviar > 0 && (
        <p>
          {`Tienes ${cantidad(sinEnviar)} órdenes sin enviar. `}
          <Link href="/ordenes">Verlas en Órdenes de compra</Link>.
        </p>
      )}
      {(total > 0 || conFiltros) && formulario}
      {total > 0 ? (
        <>
          {historial.recortado && <p className="sec">{textoDelHistorial}</p>}
          <Resultados respuesta={respuesta} conBusqueda={filtros.q !== ""} />
          <Paginacion
            mostradas={datos.length}
            total={total}
            siguiente={pagina.siguiente_cursor ? direccion(filtros, pagina.siguiente_cursor) : null}
            inicio={filtros.cursor ? direccion(filtros) : null}
          />
        </>
      ) : (
        <div className="tarjeta mb">
          {antesDelCorte ? (
            <p className="sin-margen">{historial.texto}</p>
          ) : (
            <>
              <EstadoVacio filtros={filtros} conFiltros={conFiltros} />
              {/* Sin filtros, lo que el plan deja fuera explica que «todavía no hay» habla de lo que se puede ver. */}
              {!conFiltros && historial.recortado && <p className="sec sin-margen">{historial.texto}</p>}
            </>
          )}
        </div>
      )}
      {historial.desde && <PieHistorial />}
    </>
  );
}
