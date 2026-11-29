import type { ReactNode } from "react";

export type VarianteAviso = "info" | "exito" | "atencion" | "error";

const PREFIJO: Record<VarianteAviso, string> = {
  info: "Información: ",
  exito: "Listo: ",
  atencion: "Atención: ",
  error: "Error: ",
};

export interface PropiedadesAviso {
  variante?: VarianteAviso;
  titulo?: string;
  children: ReactNode;
}

/**
 * Aviso en palabras: el error se anuncia como alerta; el resto, como estado. El color nunca va solo (D36): cada variante
 * lleva su prefijo para el lector de pantalla y su ícono, que dibuja la hoja de estilos sobre `.aviso__icono`.
 */
export function Aviso({ variante = "info", titulo, children }: PropiedadesAviso) {
  return (
    <div className={`aviso aviso--${variante}`} role={variante === "error" ? "alert" : "status"}>
      <span className="aviso__icono" aria-hidden="true" />
      <div className="aviso__texto">
        {titulo ? <p className="aviso__titulo">{titulo}</p> : null}
        <div>
          <span className="oculto-visual">{PREFIJO[variante]}</span>
          {children}
        </div>
      </div>
    </div>
  );
}
