import Link from "next/link";

import { cantidad } from "../../lib/formato";

/** Cuántas filas se muestran del total del filtro y a dónde seguir. `siguiente` e `inicio` son direcciones con los mismos
 * filtros; `null` si no corresponde. */
export function Paginacion({ mostradas, total, siguiente, inicio }: { mostradas: number; total: number; siguiente: string | null; inicio: string | null }) {
  return (
    <nav className="acciones-fila mb" aria-label="Páginas">
      <span className="sec">
        Mostrando {cantidad(mostradas)} de {cantidad(total)}
      </span>
      {inicio && (
        <Link className="btn sec2 peq" href={inicio}>
          Volver al inicio
        </Link>
      )}
      {siguiente && (
        <Link className="btn sec2 peq" href={siguiente}>
          Página siguiente
        </Link>
      )}
    </nav>
  );
}
