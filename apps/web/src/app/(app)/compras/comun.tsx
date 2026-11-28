// Lo que comparten las tres pestañas de Compras: qué va en la dirección, las pestañas y el formulario de filtros.
import Link from "next/link";

import type { components } from "../../../api/esquema";
import { FiltroSucursales } from "../../../componentes/app/FiltroSucursales";
import { type Consulta, lista, uno } from "../../../lib/consulta";

type Sucursal = components["schemas"]["FrescuraSucursal"];

/** Cada pestaña es una ruta de la API; Órdenes es la de por defecto y no se nombra en la dirección. */
export const PESTANAS = [
  { vista: "ordenes", texto: "Órdenes" },
  { vista: "productos", texto: "Productos pedidos" },
  { vista: "recepciones", texto: "Recepciones" },
] as const;
export type Vista = (typeof PESTANAS)[number]["vista"];

const ESTADOS = [
  ["enviada", "Enviada"],
  ["recepcion_parcial", "Recepción parcial"],
  ["cerrada", "Cerrada"],
  ["cerrada_con_faltante", "Cerrada con faltante"],
] as const;

export function leerFiltros(consulta: Consulta) {
  const vista: Vista =
    PESTANAS.find((p) => p.vista === uno(consulta.vista))?.vista ?? "ordenes";
  return {
    vista,
    fechaDesde: uno(consulta.fecha_desde),
    fechaHasta: uno(consulta.fecha_hasta),
    proveedores: lista(consulta.proveedor_id),
    sucursales: lista(consulta.sucursal_id),
    estados: lista(consulta.estado),
    q: uno(consulta.q),
    cursor: uno(consulta.cursor),
  };
}
export type Filtros = ReturnType<typeof leerFiltros>;

/** Los filtros como los recibe la API, sin el cursor. Recepciones no filtra por estado. */
export function parametros(f: Filtros): URLSearchParams {
  const p = new URLSearchParams();
  const valores = {
    fecha_desde: f.fechaDesde,
    fecha_hasta: f.fechaHasta,
    proveedor_id: f.proveedores.join(","),
    sucursal_id: f.sucursales.join(","),
    estado: f.vista === "recepciones" ? "" : f.estados.join(","),
    q: f.q,
  };
  for (const [nombre, valor] of Object.entries(valores))
    if (valor) p.set(nombre, valor);
  return p;
}

export function direccion(f: Filtros, cursor?: string): string {
  const p = new URLSearchParams([
    ...(f.vista === "ordenes" ? [] : [["vista", f.vista]]),
    ...parametros(f),
  ]);
  if (cursor) p.set("cursor", cursor);
  return p.size > 0 ? `/compras?${p}` : "/compras";
}

/** Al cambiar de pestaña se conservan los filtros que le sirven. La búsqueda de Órdenes (N° o proveedor) y la de producto son
 * distintas: no pasan de una a otra. */
function direccionDePestana(f: Filtros, vista: Vista): string {
  const mismaBusqueda = (vista === "ordenes") === (f.vista === "ordenes");
  return direccion({ ...f, vista, q: mismaBusqueda ? f.q : "" });
}

export function Pestanas({ filtros }: { filtros: Filtros }) {
  return (
    <nav className="pestanas" aria-label="Vistas de compras">
      {PESTANAS.map((p) => (
        <Link
          key={p.vista}
          href={direccionDePestana(filtros, p.vista)}
          aria-current={p.vista === filtros.vista ? "page" : undefined}
        >
          {p.texto}
        </Link>
      ))}
    </nav>
  );
}

export function FormularioDeFiltros({
  filtros,
  sucursales,
  proveedores,
}: {
  filtros: Filtros;
  sucursales: readonly Sucursal[];
  proveedores: readonly { id: string; nombre: string }[];
}) {
  const fechas = [
    ["fecha_desde", "Desde", filtros.fechaDesde],
    ["fecha_hasta", "Hasta", filtros.fechaHasta],
  ] as const;
  return (
    // La clave vuelve a montar el formulario al cambiar la dirección, para que los campos muestren lo filtrado. Sin campo del
    // cursor: cambiar un filtro vuelve al inicio.
    <form
      key={direccion(filtros)}
      className="filtros"
      method="get"
      action="/compras"
    >
      {filtros.vista !== "ordenes" && (
        <input type="hidden" name="vista" value={filtros.vista} />
      )}
      {fechas.map(([nombre, rotulo, valor]) => (
        <div key={nombre} className="campo">
          <label htmlFor={nombre}>{rotulo}</label>
          <input id={nombre} name={nombre} type="date" defaultValue={valor} />
        </div>
      ))}
      <div className="campo">
        <label htmlFor="proveedor_id">Proveedor</label>
        <select
          id="proveedor_id"
          name="proveedor_id"
          defaultValue={filtros.proveedores[0] ?? ""}
        >
          <option value="">Todos</option>
          {proveedores.map((p) => (
            <option key={p.id} value={p.id}>
              {p.nombre}
            </option>
          ))}
        </select>
      </div>
      <FiltroSucursales sucursales={sucursales} elegidas={filtros.sucursales} />
      {filtros.vista !== "recepciones" && (
        <fieldset>
          <legend>Estado</legend>
          {ESTADOS.map(([valor, texto]) => (
            <label key={valor} className="check">
              <input
                type="checkbox"
                name="estado"
                value={valor}
                defaultChecked={filtros.estados.includes(valor)}
              />
              {texto}
            </label>
          ))}
        </fieldset>
      )}
      <div className="campo">
        <label htmlFor="q">
          {filtros.vista === "ordenes"
            ? "N° de orden o proveedor"
            : "Código o nombre"}
        </label>
        {/* `pattern` cuenta las letras sin los espacios de los extremos, que la web recorta antes de pedir. En Órdenes también
            vale un número de una cifra: la API busca esa orden exacta. */}
        {filtros.vista === "ordenes" ? (
          <input
            id="q"
            name="q"
            type="search"
            pattern="\s*(\d|\S.*\S)\s*"
            title="mínimo 2 letras o el número de la orden"
            defaultValue={filtros.q}
          />
        ) : (
          <input
            id="q"
            name="q"
            type="search"
            minLength={2}
            pattern="\s*\S.*\S\s*"
            title="mínimo 2 letras"
            defaultValue={filtros.q}
          />
        )}
      </div>
      <button className="btn" type="submit">
        Filtrar
      </button>
    </form>
  );
}
