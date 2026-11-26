"use client";

import { useState } from "react";

import { ETIQUETA_CAMPO, valorLegible } from "./ficha";

/** Lo que dejó la herramienta `proponer_datos_proveedor` de Abastín (confianza T3): nada se guarda hasta que la persona aprieta
 * «Guardar». Los números son los que ella escribió, ya revisados por la API. */
export type PropuestaProveedor = { proveedor_id: string; proveedor: string; revision: number; cambios: Record<string, unknown>; errores: string[] };

export function TarjetaPropuestaProveedor({ p }: { p: PropuestaProveedor }) {
  const [estado, setEstado] = useState<"lista" | "guardando" | "guardada" | "corregir">("lista");
  const [mensaje, setMensaje] = useState<string | null>(null);
  const campos = Object.entries(p.cambios);
  async function guardar() {
    setEstado("guardando");
    try {
      const r = await fetch(`/flujo/proveedores/${p.proveedor_id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ revision: p.revision, cambios: p.cambios }),
      });
      const datos = (await r.json()) as { mensaje?: string; error?: { mensaje?: string } };
      setMensaje(datos.mensaje ?? datos.error?.mensaje ?? "No pude guardarlo.");
      setEstado(r.ok ? "guardada" : "lista");
    } catch {
      setMensaje("No pude conectarme. Prueba de nuevo.");
      setEstado("lista");
    }
  }
  return (
    <div className="aba-tarjeta" role="group" aria-label={`Datos para guardar en ${p.proveedor}`}>
      <strong>Esto voy a guardar en {p.proveedor}:</strong>
      {campos.length > 0 && (
        <ul className="lista-limpia">
          {campos.map(([campo, valor]) => (
            <li key={campo} className="fila-dato">
              <span>{ETIQUETA_CAMPO[campo] ?? campo}</span>
              <span>{valorLegible(campo, valor)}</span>
            </li>
          ))}
        </ul>
      )}
      {p.errores.length > 0 && (
        <div className="error-campo" role="alert">
          <p className="sin-margen">Esto no lo puedo guardar así:</p>
          <ul>{p.errores.map((e) => <li key={e}>{e}</li>)}</ul>
        </div>
      )}
      {mensaje && <p className="sin-margen">{mensaje}</p>}
      {estado === "corregir" && <p className="sec sin-margen">Dime qué corregir y te armo otra tarjeta. No guardé nada.</p>}
      {campos.length > 0 && (estado === "lista" || estado === "guardando") && (
        <div className="acciones-fila mt">
          <button className="btn peq" type="button" disabled={estado === "guardando"} onClick={() => void guardar()}>
            Guardar
          </button>
          <button className="btn fantasma peq" type="button" disabled={estado === "guardando"} onClick={() => setEstado("corregir")}>
            Corregir
          </button>
        </div>
      )}
    </div>
  );
}
