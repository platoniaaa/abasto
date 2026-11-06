import { notFound, redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { clp, num } from "../../../../lib/flujo";

type Detalle = {
  orden: { id: string; numero: number; estado: string; proveedor: string; sucursal: string; monto_total_clp: number };
  detalle: {
    codigo: string;
    descripcion: string;
    cantidad: number;
    costo_unitario_clp: number;
    monto_linea_clp: number;
    cantidad_sugerida: number | null;
    motivo_cambio: string | null;
  }[];
};

async function enviar(id: string) {
  "use server";
  await llamarApi(`/api/v1/ordenes/${id}/enviar`, { metodo: "POST" });
  redirect(`/ordenes/${id}`);
}

export default async function Orden({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const r = await llamarApi<Detalle>(`/api/v1/ordenes/${id}`);
  if (!r.ok) {
    if (r.estado === 404 || r.estado === 422) notFound();
    return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  }
  const { orden, detalle } = r.datos;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Orden de compra N° {orden.numero}</h1>
          <p className="sec">
            {orden.proveedor} · {orden.sucursal}
          </p>
        </div>
        <span className={`sello sello--${orden.estado === "enviada" ? "enviada" : "borrador"}`}>{orden.estado === "enviada" ? "Enviada" : "Borrador"}</span>
        <div className="encabezado__der">
        <a className="boton boton--secundario" href={`/flujo/archivo/ordenes/${id}/excel`}>Descargar Excel</a>
        <a className="boton boton--secundario" href={`/flujo/archivo/ordenes/${id}/pdf`}>Descargar PDF</a>
        {orden.estado === "borrador" && (
          <form action={enviar.bind(null, id)}>
            <button className="boton boton--primario" type="submit">
              Marcar como enviada
            </button>
          </form>
        )}
        </div>
      </div>
      <div className="tabla-cont" role="region" aria-label="Líneas de la orden" tabIndex={0}>
      <table>
        <thead>
          <tr>
            <th scope="col">Código</th>
            <th scope="col">Descripción</th>
            <th scope="col" className="num">Cantidad</th>
            <th scope="col" className="num">Costo</th>
            <th scope="col" className="num">Total</th>
            <th scope="col">Cambio</th>
          </tr>
        </thead>
        <tbody>
          {detalle.map((l) => (
            <tr key={l.codigo}>
              <td className="cod">{l.codigo}</td>
              <td>{l.descripcion}</td>
              <td className="num">{num(l.cantidad)}</td>
              <td className="num">{clp(l.costo_unitario_clp)}</td>
              <td className="num">{clp(l.monto_linea_clp)}</td>
              <td>{l.motivo_cambio ? `${l.motivo_cambio} (motor: ${num(l.cantidad_sugerida)})` : ""}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <td colSpan={4}>Total sin IVA</td>
            <td className="num">{clp(orden.monto_total_clp)}</td>
            <td />
          </tr>
        </tfoot>
      </table>
      </div>
    </>
  );
}
