import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { EstadoVacio } from "../../../componentes/EstadoVacio";
import { type ColumnaTabla, Tabla } from "../../../componentes/Tabla";
import { PieHistorial } from "../../../componentes/app/PieHistorial";
import { llamarApi } from "../../../lib/api";
import { clp } from "../../../lib/flujo";
import { puedo } from "../../../lib/rol";
import { ChipEstado } from "./estado";

export const metadata: Metadata = { title: "Órdenes de compra" };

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

/** La orden se nombra por su proveedor (lo que la persona reconoce) y lleva su número debajo. */
const COLUMNAS: ColumnaTabla<Orden>[] = [
  {
    clave: "orden",
    titulo: "Proveedor",
    celda: (o) => (
      <>
        <Link href={`/ordenes/${o.id}`}>{o.proveedor}</Link>
        <span className="sec">OC N° {o.numero}</span>
      </>
    ),
    encabezadoFila: true,
  },
  { clave: "sucursal", titulo: "Sucursal", celda: (o) => o.sucursal },
  { clave: "estado", titulo: "Estado", celda: (o) => <ChipEstado estado={o.estado} texto={o.estado_texto} /> },
  { clave: "lineas", titulo: "Productos", celda: (o) => o.lineas, numerica: true },
  { clave: "total", titulo: "Total sin IVA", celda: (o) => clp(o.monto_total_clp), numerica: true },
];

function Lista({ ordenes, titulo }: { ordenes: Orden[]; titulo: string }) {
  return <Tabla titulo={titulo} columnas={COLUMNAS} filas={ordenes} clave={(o) => o.id} vacio="Sin órdenes." tarjetas />;
}

export default async function Ordenes() {
  const [r, puedeAprobar, puedeRecibir, puedeArmar] = await Promise.all([
    llamarApi<Orden[]>("/api/v1/ordenes"),
    puedo("ordenes_compra.aprobar"),
    puedo("recepciones.registrar"),
    puedo("ordenes_compra.editar"),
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
          <p className="sec sin-margen">Lo que le pides a tus proveedores, desde el borrador hasta que llega. Montos sin IVA.</p>
        </div>
        {r.datos.length > 0 && (
          <div className="der">
            <Link className="btn sec2" href="/ordenes/descargar">
              Descargar varias OC
            </Link>
            {puedeArmar && (
              <Link className="btn" href="/sugerencias">
                Armar una orden
              </Link>
            )}
          </div>
        )}
      </div>
      {r.datos.length === 0 && (
        <EstadoVacio
          titulo="Todavía no tienes órdenes de compra"
          mensaje="En Sugerencias eliges qué comprar y yo armo la orden de cada proveedor. Aquí la sigues hasta que llega."
          accion={puedeArmar ? { texto: "Ver qué comprar", href: "/sugerencias" } : undefined}
        />
      )}
      {porAprobar.length > 0 && <Lista ordenes={porAprobar} titulo="Esperan tu aprobación" />}
      {porRecibir.length > 0 && <Lista ordenes={porRecibir} titulo="Por recibir" />}
      {resto.length > 0 && <Lista ordenes={resto} titulo={destacadas.size > 0 ? "Todas las demás" : "Tus órdenes"} />}
      <PieHistorial />
    </>
  );
}
