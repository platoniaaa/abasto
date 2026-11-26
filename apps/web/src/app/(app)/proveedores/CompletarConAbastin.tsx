"use client";

import { abrirAbastin } from "../PanelAbastin";

/** Abre a Abastín para completar este proveedor: pregunta lo que falta y deja una tarjeta que la persona guarda o corrige. */
export function CompletarConAbastin({ id, nombre }: { id: string; nombre: string }) {
  return (
    <button
      className="btn fantasma peq"
      type="button"
      onClick={() => abrirAbastin({ proveedor: { id, nombre } })}
    >
      Completar con Abastín
    </button>
  );
}
