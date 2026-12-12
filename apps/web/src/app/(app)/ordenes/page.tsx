import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { EstadoVacio } from "../../../componentes/EstadoVacio";
import { type ColumnaTabla, Tabla } from "../../../componentes/Tabla";
import { PieHistorial } from "../../../componentes/app/PieHistorial";
import { llamarApi } from "../../../lib/api";
import { tomarAviso } from "../../../lib/aviso_pagina";
import { clp } from "../../../lib/flujo";
import { ANCLA_POR_CONFIRMAR, type PreguntaRecepcion, TITULO_POR_CONFIRMAR } from "../../../lib/recepcion";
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
  const [r, puedeAprobar, puedeRecibir, puedeArmar, puedeDescargar] = await Promise.all([
    llamarApi<Orden[]>("/api/v1/ordenes"),
    puedo("ordenes_compra.aprobar"),
    puedo("recepciones.registrar"),
    puedo("ordenes_compra.editar"),
    puedo("ordenes_compra.descargar_sistema"),
  ]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  // Lo deja «Crear OC» en una cookie, nunca la dirección: los productos que ya estaban en otra OC y no se agregaron.
  const { ok, error } = await tomarAviso("/ordenes");
  // Las OC con la pregunta «¿Llegó el pedido?» de hoy (04 RF-COM-035), las mismas de la tarjeta de Inicio.
  const rPreguntas = puedeRecibir ? await llamarApi<{ preguntas: PreguntaRecepcion[] }>("/api/v1/recepciones/preguntas") : null;
  const conPregunta = new Set(rPreguntas?.ok ? rPreguntas.datos.preguntas.map((p) => p.orden_id) : []);
  // La bandeja de lo que espera al Administrador (RF-COM-007.CA1) y lo que está por llegar (RF-COM-014) van arriba.
  const porAprobar = puedeAprobar ? r.datos.filter((o) => o.estado === "por_aprobar") : [];
  const enCamino = puedeRecibir ? r.datos.filter((o) => o.estado === "enviada" || o.estado === "recepcion_parcial") : [];
  const porConfirmar = enCamino.filter((o) => conPregunta.has(o.id));
  const porRecibir = enCamino.filter((o) => !conPregunta.has(o.id));
  const destacadas = new Set([...porAprobar, ...enCamino].map((o) => o.id));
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
            {puedeDescargar && (
              <Link className="btn sec2" href="/ordenes/descargar">
                Descargar varias OC
              </Link>
            )}
            {puedeArmar && (
              <Link className="btn" href="/sugerencias">
                Armar una orden
              </Link>
            )}
          </div>
        )}
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {r.datos.length === 0 && (
        <EstadoVacio
          titulo="Todavía no tienes órdenes de compra"
          mensaje="En Sugerencias eliges qué comprar y yo armo la orden de cada proveedor. Aquí la sigues hasta que llega."
          accion={puedeArmar ? { texto: "Ver qué comprar", href: "/sugerencias" } : undefined}
        />
      )}
      {porAprobar.length > 0 && <Lista ordenes={porAprobar} titulo="Esperan tu aprobación" />}
      {porConfirmar.length > 0 && (
        <div id={ANCLA_POR_CONFIRMAR}>
          <Lista ordenes={porConfirmar} titulo={TITULO_POR_CONFIRMAR} />
        </div>
      )}
      {porRecibir.length > 0 && <Lista ordenes={porRecibir} titulo="Por recibir" />}
      {resto.length > 0 && <Lista ordenes={resto} titulo={destacadas.size > 0 ? "Todas las demás" : "Tus órdenes"} />}
      <PieHistorial />
    </>
  );
}
