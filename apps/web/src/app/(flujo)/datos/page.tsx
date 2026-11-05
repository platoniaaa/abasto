import { llamarApi } from "../../../lib/api";
import { num } from "../../../lib/flujo";
import { SubirPlanilla } from "./SubirPlanilla";

type Resumen = {
  empresa: string;
  proveedores: number;
  productos: number;
  ventas: number;
  ventas_desde: string | null;
  ventas_hasta: string | null;
  stock: number;
  stock_fecha: string | null;
};

export default async function Datos() {
  const r = await llamarApi<Resumen>("/api/v1/cargas/resumen");
  if (!r.ok) return <p className="error">{r.error.mensaje}</p>;
  const d = r.datos;
  return (
    <>
      <h1>Datos de {d.empresa}</h1>
      <p>
        Hay {num(d.proveedores)} proveedores, {num(d.productos)} productos, {num(d.ventas)} filas de ventas
        {d.ventas_desde ? ` (del ${d.ventas_desde} al ${d.ventas_hasta})` : ""} y {num(d.stock)} filas de stock
        {d.stock_fecha ? ` (última foto ${d.stock_fecha})` : ""}.
      </p>
      <p>Súbelas en este orden. Un archivo con errores no se guarda.</p>
      <SubirPlanilla tipo="proveedores" titulo="1. Proveedores" />
      <SubirPlanilla tipo="productos" titulo="2. Productos" />
      <SubirPlanilla tipo="ventas" titulo="3. Ventas" />
      <SubirPlanilla tipo="stock" titulo="4. Stock" />
    </>
  );
}
