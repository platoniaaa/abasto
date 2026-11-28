import type { components } from "../../api/esquema";
import { cantidad, fecha } from "../../lib/formato";

type Sucursal = components["schemas"]["FrescuraSucursal"];

/** Una línea por sucursal con stock cargado. La fecha nunca va sin cuántos productos la tienen: una carga de un solo producto
 * mueve la fecha de la sucursal. Sin stock no hay línea: lo dice su aviso. */
export const lineasDeStock = (sucursales: readonly Sucursal[]) =>
  sucursales.flatMap((s) =>
    s.stock_fecha === null
      ? []
      : [`${s.sucursal}: stock del ${fecha(s.stock_fecha)} (${cantidad(s.stock_en_fecha)} de ${cantidad(s.stock_con_foto)} productos con stock de esa fecha).`],
  );

/** Una línea por sucursal con ventas cargadas; sin ventas lo dice su aviso. */
export const lineasDeVentas = (sucursales: readonly Sucursal[]) =>
  sucursales.flatMap((s) => (s.ventas_hasta === null ? [] : [`${s.sucursal}: ventas cargadas hasta el ${fecha(s.ventas_hasta)}.`]));

/** La fecha de los datos, arriba de cada pantalla. */
export function FechaDatos({ lineas }: { lineas: readonly string[] }) {
  if (lineas.length === 0) return null;
  return (
    <div className="mb">
      {lineas.map((l) => (
        <p key={l} className="sin-margen">
          {l}
        </p>
      ))}
    </div>
  );
}
