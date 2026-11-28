import type { components } from "../../api/esquema";

type Sucursal = components["schemas"]["FrescuraSucursal"];

/** Las casillas de sucursal de un formulario de filtros, solo con las visibles. Con una sola no hay nada que elegir. */
export function FiltroSucursales({ sucursales, elegidas }: { sucursales: readonly Sucursal[]; elegidas: readonly string[] }) {
  if (sucursales.length < 2) return null;
  return (
    <fieldset>
      <legend>Sucursal</legend>
      {sucursales.map((s) => (
        <label key={s.sucursal_id} className="check">
          <input type="checkbox" name="sucursal_id" value={s.sucursal_id} defaultChecked={elegidas.includes(s.sucursal_id)} />
          {s.sucursal}
        </label>
      ))}
    </fieldset>
  );
}
