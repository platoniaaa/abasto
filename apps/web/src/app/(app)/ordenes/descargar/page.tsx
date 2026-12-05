import { ChevronLeft } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { llamarApi } from "../../../../lib/api";
import { diaEnSantiago } from "../../../../lib/formato";
import { rolConSucursales } from "../../../../lib/permisos";
import { rolActual } from "../../../../lib/rol";
import { textoDeError } from "./errores";

export const metadata: Metadata = { title: "Descargar órdenes para tu sistema" };

type Sucursal = { id: string; codigo: string; nombre: string };
type Proveedor = { id: string; nombre: string };

/** Varias OC aprobadas en un solo archivo «para tu sistema» (bloque 5): el formulario va directo a la descarga. */
export default async function DescargarOrdenes({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  // Solo códigos conocidos: un texto cualquiera en la dirección no se muestra como aviso.
  const error = textoDeError((await searchParams).error);
  const [sucursales, proveedores, rol] = await Promise.all([
    llamarApi<{ datos: Sucursal[] }>("/api/v1/sucursales"),
    llamarApi<Proveedor[]>("/api/v1/proveedores"),
    rolActual(),
  ]);
  const hoy = diaEnSantiago(new Date().toISOString());
  const inicioDelMes = `${hoy.slice(0, 8)}01`;
  return (
    <>
      <Link className="volver" href="/ordenes">
        <ChevronLeft size={20} strokeWidth={1.75} aria-hidden="true" />
        Órdenes de compra
      </Link>
      <div className="encabezado">
        <div>
          <h1>Descargar órdenes para tu sistema</h1>
          <p className="sec sin-margen">
            Un solo archivo con una fila por línea de cada orden, para cargarlo en tu sistema de compras o contabilidad. Incluye las
            órdenes aprobadas, enviadas, recibidas y cerradas del rango. No incluye las anuladas ni las que importaste desde tu sistema.
          </p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {rol !== null && rolConSucursales(rol) && <div className="aviso info" role="status"><p>Solo verás las órdenes de tus sucursales.</p></div>}
      <section className="tarjeta mb" aria-labelledby="t-descargar">
        <h2 id="t-descargar">Qué órdenes</h2>
        <form method="get" action="/flujo/archivo/ordenes/sistema" className="formulario">
          <div className="campo">
            <label htmlFor="desde">Desde</label>
            <input id="desde" name="desde" type="date" required defaultValue={inicioDelMes} />
          </div>
          <div className="campo">
            <label htmlFor="hasta">Hasta</label>
            <input id="hasta" name="hasta" type="date" required defaultValue={hoy} />
          </div>
          <div className="campo">
            <label htmlFor="sucursal_id">Sucursal</label>
            <select id="sucursal_id" name="sucursal_id" defaultValue="">
              <option value="">Todas</option>
              {(sucursales.ok ? sucursales.datos.datos : []).map((s) => (
                <option key={s.id} value={s.id}>{s.nombre}</option>
              ))}
            </select>
          </div>
          <div className="campo">
            <label htmlFor="proveedor_id">Proveedor</label>
            <select id="proveedor_id" name="proveedor_id" defaultValue="">
              <option value="">Todos</option>
              {(proveedores.ok ? proveedores.datos : []).map((p) => (
                <option key={p.id} value={p.id}>{p.nombre}</option>
              ))}
            </select>
          </div>
          <div className="campo">
            <label htmlFor="formato">Formato</label>
            <select id="formato" name="formato" defaultValue="csv">
              <option value="csv">CSV</option>
              <option value="xlsx">Excel</option>
              <option value="json">JSON</option>
            </select>
          </div>
          <p className="sec">
            Si a una línea le falta un dato (por ejemplo el RUT del proveedor), la línea sale igual y se marca en la columna Aviso, que
            siempre va en el archivo. Hasta 3 meses por descarga.
          </p>
          <button className="btn" type="submit">Descargar</button>
        </form>
      </section>
      <p className="sec"><small>Cada descarga queda registrada en la auditoría.</small></p>
    </>
  );
}
