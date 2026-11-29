import type { ButtonHTMLAttributes } from "react";

export interface PropiedadesBoton extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** `destacado` es el ámbar con texto oscuro, para fondos petróleo; `peligro`, para lo que no se deshace. */
  variante?: "primario" | "secundario" | "fantasma" | "destacado" | "peligro";
  pequeno?: boolean;
  cargando?: boolean;
}

export function Boton({ variante = "primario", pequeno = false, cargando = false, type = "button", className, disabled, ...resto }: PropiedadesBoton) {
  const clases = `boton boton--${variante}${pequeno ? " boton--pequeno" : ""}${className ? ` ${className}` : ""}`;
  return <button {...resto} type={type} className={clases} disabled={disabled || cargando} aria-busy={cargando ? "true" : undefined} />;
}
