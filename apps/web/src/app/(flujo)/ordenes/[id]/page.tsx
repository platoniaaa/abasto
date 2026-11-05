import { notFound, redirect } from "next/navigation";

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
    return <p className="error">{r.error.mensaje}</p>;
  }
  const { orden, detalle } = r.datos;
  return (
    <>
      <h1>Orden de compra N° {orden.numero}</h1>
      <p>
        {orden.proveedor} · {orden.sucursal} · <strong>{orden.estado === "enviada" ? "Enviada" : "Borrador"}</strong>
      </p>
      <div className="fila-acciones">
        <a href={`/flujo/archivo/ordenes/${id}/excel`}>Descargar Excel</a>
        <a href={`/flujo/archivo/ordenes/${id}/pdf`}>Descargar PDF</a>
        {orden.estado === "borrador" && (
          <form action={enviar.bind(null, id)}>
            <button className="boton boton--primario" type="submit">
              Marcar como enviada
            </button>
          </form>
        )}
      </div>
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
              <td>{l.codigo}</td>
              <td>{l.descripcion}</td>
              <td className="num">{num(l.cantidad)}</td>
              <td className="num">{clp(l.costo_unitario_clp)}</td>
              <td className="num">{clp(l.monto_linea_clp)}</td>
              <td>{l.motivo_cambio ? `${l.motivo_cambio} (motor: ${num(l.cantidad_sugerida)})` : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="num">
        <strong>Total sin IVA: {clp(orden.monto_total_clp)}</strong>
      </p>
    </>
  );
}
