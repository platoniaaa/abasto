"use client";

import { type ReactNode, useEffect, useId, useRef } from "react";

import { Boton } from "./Boton";

export interface PropiedadesDialogo {
  abierto: boolean;
  titulo: string;
  onCerrar: () => void;
  children: ReactNode;
  acciones?: ReactNode;
}

/** `<dialog>` nativo con `showModal()`: el foco atrapado, Escape y el retorno del foco los hace el navegador (D37). */
export function Dialogo({ abierto, titulo, onCerrar, children, acciones }: PropiedadesDialogo) {
  const ref = useRef<HTMLDialogElement>(null);
  const idTitulo = useId();
  useEffect(() => {
    const dialogo = ref.current;
    if (!dialogo) return;
    if (abierto && !dialogo.open) dialogo.showModal();
    if (!abierto && dialogo.open) dialogo.close();
  }, [abierto]);
  return (
    <dialog
      ref={ref}
      className="dialogo"
      aria-labelledby={idTitulo}
      onClose={onCerrar}
      onClick={(evento) => {
        if (evento.target === ref.current) ref.current?.close();
      }}
    >
      <div className="dialogo__contenido">
        <h2 id={idTitulo}>{titulo}</h2>
        {children}
        <div className="dialogo__acciones">
          {acciones}
          <Boton variante="secundario" onClick={() => ref.current?.close()}>
            Cerrar
          </Boton>
        </div>
      </div>
    </dialog>
  );
}
