import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { EstadoVacio } from "../../../componentes/EstadoVacio";
import { type ColumnaTabla, Tabla } from "../../../componentes/Tabla";
import { Paginacion } from "../../../componentes/app/Paginacion";
import { llamarApi } from "../../../lib/api";
import { type Consulta, uno } from "../../../lib/consulta";
import { clp } from "../../../lib/flujo";
import { puedo } from "../../../lib/rol";
import {
  ESTADOS,
  type ListaProductos,
  type ProductoFila,
  textoEstado,
} from "./catalogo";

export const metadata: Metadata = { title: "Productos" };

type Filtros = { q: string; estado: string; critico: string; cursor: string };

function direccion(f: Filtros, cursor?: string): string {
  const p = new URLSearchParams();
  if (f.q) p.set("q", f.q);
  if (f.estado) p.set("estado", f.estado);
  if (f.critico) p.set("critico", f.critico);
  if (cursor) p.set("cursor", cursor);
  const texto = p.toString();
  return texto ? `/productos?${texto}` : "/productos";
}

function consultaApi(f: Filtros): string {
  const p = new URLSearchParams();
  if (f.q.length >= 2) p.set("q", f.q);
  if (ESTADOS.some(([v]) => v === f.estado))
    p.set("estado_ciclo_vida", f.estado);
  if (f.critico === "si") p.set("es_critico", "true");
  if (f.cursor) p.set("cursor", f.cursor);
  const texto = p.toString();
  return texto ? `/api/v1/productos?${texto}` : "/api/v1/productos";
}

/** Las columnas de la lista: el producto la nombra; las marcas van como insignias y el botón al borde derecho. */
function columnas(editar: boolean, conMarcas: boolean): ColumnaTabla<ProductoFila>[] {
  const todas: ColumnaTabla<ProductoFila>[] = [
    {
      clave: "producto",
      titulo: "Producto",
      celda: (p) => (
        <>
          <Link href={`/productos/${p.id}`}>{p.descripcion ?? p.codigo}</Link>
          <span className="sec cod">{p.codigo}</span>
        </>
      ),
      encabezadoFila: true,
    },
    {
      clave: "proveedor",
      titulo: "Proveedor principal",
      celda: (p) =>
        p.proveedor_nombre ?? <span className="sin-dato">Sin proveedor</span>,
    },
    {
      clave: "costo",
      titulo: "Costo unitario",
      celda: (p) =>
        p.costo_unitario_clp === null ? (
          <span className="sin-dato">Sin dato</span>
        ) : (
          clp(p.costo_unitario_clp)
        ),
      numerica: true,
    },
    {
      clave: "estado",
      titulo: "Estado",
      celda: (p) => (
        <span
          className={`chip ${p.estado_ciclo_vida === "activo" ? "neutro" : "gris"}`}
        >
          {textoEstado(p.estado_ciclo_vida)}
        </span>
      ),
    },
    {
      clave: "marcas",
      titulo: "Marcas",
      celda: (p) =>
        p.es_critico || p.es_estacional_declarado || p.no_reponer ? (
          <span className="chips">
            {p.es_critico && <span className="chip ambar">Crítico</span>}
            {p.no_reponer && <span className="chip gris">No reponer</span>}
            {p.es_estacional_declarado && (
              <span className="chip neutro">De temporada</span>
            )}
          </span>
        ) : (
          <span className="sin-dato">Ninguna</span>
        ),
    },
    {
      clave: "accion",
      titulo: "Acciones",
      celda: (p) => (
        <span className="celda-accion">
          <Link
            className="btn sec2 peq"
            href={`/productos/${p.id}`}
            aria-label={`${editar ? "Cambiar" : "Ver"} ${p.descripcion ?? p.codigo}`}
          >
            {editar ? "Cambiar" : "Ver"}
          </Link>
        </span>
      ),
    },
  ];
  // Si ningún producto de la página tiene marcas, la columna diría «Ninguna» en cada fila: no se muestra.
  return conMarcas ? todas : todas.filter((c) => c.clave !== "marcas");
}

/** Los productos de la empresa (especificación del 27-11-2026): buscar, crear y cambiar sin planilla. */
export default async function Productos({
  searchParams,
}: {
  searchParams: Promise<Consulta>;
}) {
  const consulta = await searchParams;
  const filtros: Filtros = {
    q: uno(consulta.q),
    estado: uno(consulta.estado),
    critico: uno(consulta.critico),
    cursor: uno(consulta.cursor),
  };
  const [r, editar] = await Promise.all([
    llamarApi<ListaProductos>(consultaApi(filtros)),
    puedo("productos.editar"),
  ]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const conFiltros =
    filtros.q !== "" || filtros.estado !== "" || filtros.critico !== "";
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Productos</h1>
          <p className="sec sin-margen">
            Lo que vendes, con su costo y su proveedor principal. Cámbialos aquí
            o con la planilla de productos: Abasto los calcula igual.
          </p>
        </div>
        {editar && (
          <div className="der">
            <Link className="btn" href="/productos/nuevo">
              Nuevo producto
            </Link>
          </div>
        )}
      </div>
      {/* Sin productos todavía no hay nada que buscar: el vacío lleva el siguiente paso. */}
      {(r.datos.datos.length > 0 || conFiltros || filtros.cursor !== "") && (
        <form
          key={direccion(filtros)}
          className="filtros"
          method="get"
          action="/productos"
        >
          <div className="campo">
            <label htmlFor="q">Código o descripción</label>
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
            <label htmlFor="estado">Estado</label>
            <select id="estado" name="estado" defaultValue={filtros.estado}>
              <option value="">Todos</option>
              {ESTADOS.map(([valor, texto]) => (
                <option key={valor} value={valor}>
                  {texto}
                </option>
              ))}
            </select>
          </div>
          <label className="check">
            <input
              type="checkbox"
              name="critico"
              value="si"
              defaultChecked={filtros.critico === "si"}
            />{" "}
            Solo críticos
          </label>
          <button className="btn sec2" type="submit">
            Buscar
          </button>
        </form>
      )}
      {r.datos.datos.length === 0 && !conFiltros && !filtros.cursor && (
        <EstadoVacio
          titulo="Todavía no tienes productos"
          mensaje="Súbelos con la planilla de productos en Cargas o créalos uno por uno. Con tus productos, sus costos y sus proveedores calculo qué comprar."
          accion={
            editar
              ? { texto: "Subir mis productos", href: "/datos" }
              : undefined
          }
        />
      )}
      {r.datos.datos.length === 0 && (conFiltros || filtros.cursor) && (
        <Aviso variante="info">Ningún producto cumple esta búsqueda.</Aviso>
      )}
      {r.datos.datos.length > 0 && (
        <>
          <Tabla
            titulo="Lista de productos"
            columnas={columnas(editar, r.datos.datos.some((p) => p.es_critico || p.es_estacional_declarado))}
            filas={r.datos.datos}
            clave={(p) => p.id}
            vacio="Sin productos."
            tarjetas
          />
          <Paginacion
            mostradas={r.datos.datos.length}
            total={r.datos.pagina.total ?? r.datos.datos.length}
            siguiente={
              r.datos.pagina.siguiente_cursor
                ? direccion(filtros, r.datos.pagina.siguiente_cursor)
                : null
            }
            inicio={filtros.cursor ? direccion(filtros) : null}
          />
        </>
      )}
    </>
  );
}
