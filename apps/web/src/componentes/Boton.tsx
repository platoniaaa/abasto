import type { ButtonHTMLAttributes } from "react";

export interface PropiedadesBoton extends ButtonHTMLAttributes<HTMLButtonElement> {
  variante?: "primario" | "secundario" | "fantasma";
  pequeno?: boolean;
  cargando?: boolean;
}

export function Boton({ variante = "primario", pequeno = false, cargando = false, type = "button", className, disabled, ...resto }: PropiedadesBoton) {
  const clases = `boton boton--${variante}${pequeno ? " boton--pequeno" : ""}${className ? ` ${className}` : ""}`;
  return <button {...resto} type={type} className={clases} disabled={disabled || cargando} aria-busy={cargando ? "true" : undefined} />;
}
