import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { PieHistorial } from "../../../componentes/app/PieHistorial";
import { llamarApi } from "../../../lib/api";
import { clp } from "../../../lib/flujo";
import { puedo } from "../../../lib/rol";
import { ChipEstado } from "./estado";

type Orden = {
  id: string;
  numero: number;
  estado: string;
  estado_texto: string;
  proveedor: string;
  sucursal: string;
  monto_total_clp: number;
  lineas: number;
};

function Tabla({ ordenes, titulo }: { ordenes: Orden[]; titulo: string }) {
  return (
    <div className="tabla-cont mb" role="region" aria-label={titulo} tabIndex={0}>
      <table>
        <thead>
          <tr>
            <th scope="col">N°</th>
            <th scope="col">Proveedor</th>
            <th scope="col">Sucursal</th>
            <th scope="col">Estado</th>
            <th scope="col" className="num">Líneas</th>
            <th scope="col" className="num">Total sin IVA</th>
          </tr>
        </thead>
        <tbody>
          {ordenes.map((o) => (
            <tr key={o.id}>
              <td>
                <Link href={`/ordenes/${o.id}`}>{o.numero}</Link>
              </td>
              <td>{o.proveedor}</td>
              <td>{o.sucursal}</td>
              <td>
                <ChipEstado estado={o.estado} texto={o.estado_texto} />
              </td>
              <td className="num">{o.lineas}</td>
              <td className="num">{clp(o.monto_total_clp)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default async function Ordenes() {
  const [r, puedeAprobar, puedeRecibir] = await Promise.all([
    llamarApi<Orden[]>("/api/v1/ordenes"),
    puedo("ordenes_compra.aprobar"),
    puedo("recepciones.registrar"),
  ]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  // La bandeja de lo que espera al Administrador (RF-COM-007.CA1) y lo que está por llegar (RF-COM-014) van arriba.
  const porAprobar = puedeAprobar ? r.datos.filter((o) => o.estado === "por_aprobar") : [];
  const porRecibir = puedeRecibir ? r.datos.filter((o) => o.estado === "enviada" || o.estado === "recepcion_parcial") : [];
  const destacadas = new Set([...porAprobar, ...porRecibir].map((o) => o.id));
  const resto = r.datos.filter((o) => !destacadas.has(o.id));
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Órdenes de compra</h1>
          <p className="sec">Montos sin IVA.</p>
        </div>
      </div>
      {r.datos.length === 0 && <p className="tarjeta">Aún no hay órdenes. Ármalas desde Sugerencias.</p>}
      {porAprobar.length > 0 && (
        <section aria-labelledby="t-aprobar">
          <h2 id="t-aprobar">Esperan tu aprobación</h2>
          <Tabla ordenes={porAprobar} titulo="Órdenes por aprobar" />
        </section>
      )}
      {porRecibir.length > 0 && (
        <section aria-labelledby="t-recibir">
          <h2 id="t-recibir">Por recibir</h2>
          <Tabla ordenes={porRecibir} titulo="Órdenes por recibir" />
        </section>
      )}
      {resto.length > 0 && (
        <section aria-labelledby="t-todas">
          {destacadas.size > 0 && <h2 id="t-todas">Todas las demás</h2>}
          <Tabla ordenes={resto} titulo="Órdenes de compra" />
        </section>
      )}
      <PieHistorial />
    </>
  );
}
