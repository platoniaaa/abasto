import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { Paginacion } from "../../../componentes/app/Paginacion";
import { llamarApi } from "../../../lib/api";
import { type Consulta, uno } from "../../../lib/consulta";
import { clp } from "../../../lib/flujo";
import { puedo } from "../../../lib/rol";
import { ESTADOS, type ListaProductos, textoEstado } from "./catalogo";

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
  if (ESTADOS.some(([v]) => v === f.estado)) p.set("estado_ciclo_vida", f.estado);
  if (f.critico === "si") p.set("es_critico", "true");
  if (f.cursor) p.set("cursor", f.cursor);
  const texto = p.toString();
  return texto ? `/api/v1/productos?${texto}` : "/api/v1/productos";
}

/** Los productos de la empresa (especificación del 27-11-2026): buscar, crear y cambiar sin planilla. */
export default async function Productos({ searchParams }: { searchParams: Promise<Consulta> }) {
  const consulta = await searchParams;
  const filtros: Filtros = { q: uno(consulta.q), estado: uno(consulta.estado), critico: uno(consulta.critico), cursor: uno(consulta.cursor) };
  const [r, editar] = await Promise.all([llamarApi<ListaProductos>(consultaApi(filtros)), puedo("productos.editar")]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const conFiltros = filtros.q !== "" || filtros.estado !== "" || filtros.critico !== "";
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Productos</h1>
          <p className="sec sin-margen">
            Tu lista de productos: costo, proveedor principal, mínimo de compra y marcas como crítico o de temporada. Puedes crearlos y cambiarlos aquí o con la planilla de productos; Abasto los calcula igual.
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
      <form key={direccion(filtros)} className="filtros" method="get" action="/productos">
        <div className="campo">
          <label htmlFor="q">Código o descripción</label>
          <input id="q" name="q" type="search" minLength={2} pattern="\s*\S.*\S\s*" title="mínimo 2 letras" defaultValue={filtros.q} />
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
          <input type="checkbox" name="critico" value="si" defaultChecked={filtros.critico === "si"} /> Solo críticos
        </label>
        <button className="btn" type="submit">
          Buscar
        </button>
      </form>
      {r.datos.datos.length === 0 && !conFiltros && !filtros.cursor && (
        <Aviso variante="info">Todavía no tienes productos. Créalos con «Nuevo producto» o súbelos en Cargas con la planilla de productos.</Aviso>
      )}
      {r.datos.datos.length === 0 && (conFiltros || filtros.cursor) && <Aviso variante="info">Ningún producto cumple esta búsqueda.</Aviso>}
      {r.datos.datos.length > 0 && (
        <>
          <div className="tabla-cont" role="region" aria-label="Productos" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th scope="col">Producto</th>
                  <th scope="col">Proveedor principal</th>
                  <th scope="col" className="num">Costo unitario</th>
                  <th scope="col">Estado</th>
                  <th scope="col">Marcas</th>
                  <th scope="col"><span className="oculto-visual">Acciones</span></th>
                </tr>
              </thead>
              <tbody>
                {r.datos.datos.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <Link href={`/productos/${p.id}`}>{p.descripcion ?? p.codigo}</Link>
                      <div className="sec cod">{p.codigo}</div>
                    </td>
                    <td>{p.proveedor_nombre ?? "Sin proveedor"}</td>
                    <td className="num">{p.costo_unitario_clp === null ? "Sin dato" : clp(p.costo_unitario_clp)}</td>
                    <td>{textoEstado(p.estado_ciclo_vida)}</td>
                    <td>{[p.es_critico ? "Crítico" : null, p.es_estacional_declarado ? "De temporada" : null].filter(Boolean).join(", ") || "—"}</td>
                    <td>
                      <Link className="btn sec2 peq" href={`/productos/${p.id}`}>
                        {editar ? "Cambiar" : "Ver"}
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Paginacion
            mostradas={r.datos.datos.length}
            total={r.datos.pagina.total ?? r.datos.datos.length}
            siguiente={r.datos.pagina.siguiente_cursor ? direccion(filtros, r.datos.pagina.siguiente_cursor) : null}
            inicio={filtros.cursor ? direccion(filtros) : null}
          />
        </>
      )}
    </>
  );
}
