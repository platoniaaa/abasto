import Link from "next/link";

import { llamarApi } from "../../../lib/api";
import { clp } from "../../../lib/flujo";

type Orden = {
  id: string;
  numero: number;
  estado: string;
  proveedor: string;
  sucursal: string;
  monto_total_clp: number;
  lineas: number;
};

export default async function Ordenes() {
  const r = await llamarApi<Orden[]>("/api/v1/ordenes");
  if (!r.ok) return <p className="error">{r.error.mensaje}</p>;
  return (
    <>
      <h1>Órdenes de compra</h1>
      {r.datos.length === 0 && <p>Aún no hay órdenes. Ármalas desde Sugerencias.</p>}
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
          {r.datos.map((o) => (
            <tr key={o.id}>
              <td>
                <Link href={`/ordenes/${o.id}`}>{o.numero}</Link>
              </td>
              <td>{o.proveedor}</td>
              <td>{o.sucursal}</td>
              <td>{o.estado === "enviada" ? "Enviada" : "Borrador"}</td>
              <td className="num">{o.lineas}</td>
              <td className="num">{clp(o.monto_total_clp)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
