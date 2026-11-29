import "./Abastin.css";

export type TamanoAbastin = "s" | "m" | "l";

/** El lado del círculo en píxeles: fija el espacio de la imagen antes de que cargue. */
const LADO: Record<TamanoAbastin, number> = { s: 32, m: 48, l: 72 };

export interface PropiedadesAbastin {
  tamano?: TamanoAbastin;
  /** Texto alternativo. Con `""` la imagen es decorativa: úsalo cuando su nombre ya está escrito al lado. */
  alt?: string;
}

/** Abastín, el comprador digital: el carrito con forma de «a», dentro de un círculo. */
export function Abastin({ tamano = "m", alt = "Abastín" }: PropiedadesAbastin) {
  const lado = LADO[tamano];
  return (
    <span className={`abastin abastin--${tamano}`}>
      {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
      <img src="/marca/abasto-logo-simbolo-transparente.png" alt={alt} width={lado} height={lado} />
    </span>
  );
}
