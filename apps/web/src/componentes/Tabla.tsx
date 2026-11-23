import type { ReactNode } from "react";

export interface ColumnaTabla<T> {
  clave: string;
  titulo: string;
  celda: (fila: T) => ReactNode;
  numerica?: boolean;
}

export interface PropiedadesTabla<T> {
  titulo: string;
  columnas: readonly ColumnaTabla<T>[];
  filas: readonly T[];
  clave: (fila: T) => string;
  vacio: string;
}

export function Tabla<T>({ titulo, columnas, filas, clave, vacio }: PropiedadesTabla<T>) {
  return (
    <div className="tabla-cont" role="region" aria-label={titulo} tabIndex={0}>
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
                {columnas.map((c) => (
                  <td key={c.clave} className={c.numerica ? "num" : undefined}>
                    {c.celda(fila)}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
