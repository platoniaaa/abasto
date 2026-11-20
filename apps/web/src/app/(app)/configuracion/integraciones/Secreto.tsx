"use client";

import { useActionState } from "react";

type Estado = { error?: string; secreto?: string; ruta?: string; id?: string };

/** Crea el receptor (o rota su secreto) y muestra el secreto una sola vez, en esta pantalla: nunca vuelve en la URL. */
export function Secreto({ accion, boton, origen }: { accion: (previo: Estado, datos: FormData) => Promise<Estado>; boton: string; origen: string }) {
  const [estado, enviar, enviando] = useActionState(accion, {});
  if (estado.secreto) {
    return (
      <div className="aviso exito" role="status">
        <p>
          <strong>Copia ahora estos dos datos y entrégalos a quien programa el envío.</strong> El secreto no se vuelve a mostrar; si se pierde, rótalo.
        </p>
        <div className="campo">
          <label htmlFor="ruta-receptor">Dirección (cambia {"{tipo}"} por productos, proveedores, stock o ventas)</label>
          <input id="ruta-receptor" type="text" readOnly value={`${origen}${estado.ruta ?? ""}`} onFocus={(e) => e.currentTarget.select()} />
        </div>
        <div className="campo">
          <label htmlFor="secreto-receptor">Secreto de firma</label>
          <input id="secreto-receptor" type="text" readOnly value={estado.secreto} onFocus={(e) => e.currentTarget.select()} autoComplete="off" />
        </div>
        {estado.id && (
          <p>
            <a href={`/configuracion/integraciones?id=${estado.id}`}>Ver el receptor y su bitácora</a>
          </p>
        )}
      </div>
    );
  }
  return (
    <form action={enviar}>
      {estado.error && (
        <div className="aviso error" role="alert">
          <p>{estado.error}</p>
        </div>
      )}
      <button className="btn" type="submit" disabled={enviando}>
        {enviando ? "Un momento…" : boton}
      </button>
    </form>
  );
}
