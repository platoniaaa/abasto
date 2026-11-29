"use client";

import "./ejemplo.css";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { quitarEjemplo } from "./acciones";

type Estado = { fase: "reposo" } | { fase: "confirmar" } | { fase: "quitando" } | { fase: "error"; mensaje: string };

/** «Quitar el ejemplo y subir mis datos»: pide confirmar (no se puede deshacer), quita el ejemplo y lleva a Cargas. */
export function QuitarEjemplo() {
  const router = useRouter();
  const [estado, setEstado] = useState<Estado>({ fase: "reposo" });

  async function quitar() {
    setEstado({ fase: "quitando" });
    const r = await quitarEjemplo().catch(() => ({ ok: false as const, mensaje: "Se cortó la conexión con Abasto. Inténtalo de nuevo." }));
    if (!r.ok) {
      setEstado({ fase: "error", mensaje: r.mensaje });
      return;
    }
    router.push("/datos");
    router.refresh();
  }

  if (estado.fase === "reposo" || estado.fase === "error") {
    return (
      <div className="ejemplo-quitar">
        {estado.fase === "error" && (
          <p className="error-campo sin-margen" role="alert">
            {estado.mensaje}
          </p>
        )}
        <button className="btn sec2" type="button" onClick={() => setEstado({ fase: "confirmar" })}>
          Quitar el ejemplo y subir mis datos
        </button>
      </div>
    );
  }
  return (
    <div className="ejemplo-quitar" role="group" aria-label="Confirmar que quieres quitar el ejemplo">
      <p className="sin-margen">Se borran los productos, proveedores, ventas y stock del ejemplo, y lo que hayas armado con ellos. No se puede deshacer.</p>
      <div className="ejemplo-quitar__acciones">
        <button className="btn" type="button" disabled={estado.fase === "quitando"} aria-busy={estado.fase === "quitando"} onClick={() => void quitar()}>
          {estado.fase === "quitando" ? "Quitando el ejemplo…" : "Sí, quitar el ejemplo"}
        </button>
        <button className="btn fantasma" type="button" disabled={estado.fase === "quitando"} onClick={() => setEstado({ fase: "reposo" })}>
          Dejarlo por ahora
        </button>
      </div>
    </div>
  );
}
