import type { ReactNode } from "react";

export interface ColumnaTabla<T> {
  clave: string;
  titulo: string;
  celda: (fila: T) => ReactNode;
  numerica?: boolean;
  /** La celda que nombra la fila: sale como `th scope="row"`. */
  encabezadoFila?: boolean;
}

export interface PropiedadesTabla<T> {
  titulo: string;
  columnas: readonly ColumnaTabla<T>[];
  filas: readonly T[];
  clave: (fila: T) => string;
  vacio: string;
  /** En el teléfono la tabla pasa a tarjetas con los mismos datos. */
  tarjetas?: boolean;
}

export function Tabla<T>({ titulo, columnas, filas, clave, vacio, tarjetas = false }: PropiedadesTabla<T>) {
  const tabla = (
    <div className={tarjetas ? "tabla-cont tabla-ancha mb" : "tabla-cont"} role="region" aria-label={titulo} tabIndex={0}>
      <table>
        <caption>{titulo}</caption>
        <thead>
          <tr>
            {columnas.map((c) => (
              <th key={c.clave} scope="col" className={c.numerica ? "num" : undefined}>
                {c.titulo}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {filas.length === 0 ? (
            <tr>
              <td colSpan={columnas.length} className="tabla-vacia">
                {vacio}
              </td>
            </tr>
          ) : (
            filas.map((fila) => (
              <tr key={clave(fila)}>
                {columnas.map((c) => {
                  const Celda = c.encabezadoFila ? "th" : "td";
                  return (
                    <Celda key={c.clave} scope={c.encabezadoFila ? "row" : undefined} className={c.numerica ? "num" : undefined}>
                      {c.celda(fila)}
                    </Celda>
                  );
                })}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
  if (!tarjetas) return tabla;
  return (
    <>
      {tabla}
      {/* El `caption` se esconde con la tabla: este es el título que se ve. La lista ya lo anuncia con su nombre. */}
      <p className="tarjetas-titulo" aria-hidden="true">
        {titulo}
      </p>
      {/* Fuera del teléfono la hoja de estilos esconde las tarjetas; en el teléfono, la tabla. */}
      <ul className="tarjetas-movil" aria-label={titulo}>
        {filas.length === 0 ? (
          <li className="tarjeta">{vacio}</li>
        ) : (
          filas.map((fila) => (
            <li key={clave(fila)} className="tarjeta">
              <dl>
                {columnas.map((c) => (
                  <div key={c.clave}>
                    <dt>{c.titulo}</dt>
                    <dd>{c.celda(fila)}</dd>
                  </div>
                ))}
              </dl>
            </li>
          ))
        )}
      </ul>
    </>
  );
}
