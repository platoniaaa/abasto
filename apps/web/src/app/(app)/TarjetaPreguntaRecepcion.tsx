"use client";

import { useState } from "react";

import {
  BOTON_NO_LLEGO,
  BOTON_PARCIAL,
  ENLACE_SEGUIMIENTO,
  RUTA_SEGUIMIENTO,
  type RespuestaRecepcion,
  type TarjetaRecepcion,
  botonConfirmar,
  rutaPregunta,
  textoAlertaFija,
} from "../../lib/recepcion";

/** La tarjeta «¿Llegó el pedido?» que dejó la herramienta `ver_preguntas_recepcion` (04 RF-COM-035). Abasto no registra nada:
 * la persona responde con estos botones. «Llegó parcial» lleva al detalle de la OC, donde escribe cuánto llegó. */
export function TarjetaPreguntaRecepcion({ p }: { p: TarjetaRecepcion }) {
  const [estado, setEstado] = useState<"lista" | "enviando" | "hecha">("lista");
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [seguimiento, setSeguimiento] = useState(false);
  // Una clave por respuesta: si la red falla y la persona aprieta otra vez, la API no registra dos veces; y si cambia de
  // respuesta, la otra no choca con la clave de la primera.
  const [claves] = useState(() => ({ completo: crypto.randomUUID(), no_llego: crypto.randomUUID() }));
  async function responder(respuesta: "completo" | "no_llego") {
    setEstado("enviando");
    try {
      const r = await fetch(`/flujo/recepciones/${p.orden_id}/responder`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ revision: p.revision, respuesta, clave: claves[respuesta] }),
      });
      const datos = (await r.json()) as Partial<RespuestaRecepcion> & { error?: { mensaje?: string } };
      setMensaje(datos.mensaje ?? datos.error?.mensaje ?? "No pude guardar tu respuesta.");
      setSeguimiento(r.ok && datos.seguimiento_disponible === true);
      setEstado(r.ok ? "hecha" : "lista");
    } catch {
      setMensaje("No pude conectarme. Prueba de nuevo.");
      setEstado("lista");
    }
  }
  return (
    <div className="aba-tarjeta" role="group" aria-label={p.texto}>
      <strong>{p.texto}</strong>
      {p.alerta_fija && <div className="sec">{textoAlertaFija(p.dias_sin_confirmar)}</div>}
      {mensaje && <p className="sin-margen">{mensaje}</p>}
      {seguimiento && (
        <p className="sin-margen">
          <a href={RUTA_SEGUIMIENTO}>{ENLACE_SEGUIMIENTO}</a>
        </p>
      )}
      {estado !== "hecha" && (
        <div className="acciones-fila mt">
          <button className="btn peq" type="button" disabled={estado === "enviando"} onClick={() => void responder("completo")}>
            {botonConfirmar(p.tipo)}
          </button>
          <a className="btn sec2 peq" href={rutaPregunta(p.orden_id)}>
            {BOTON_PARCIAL}
          </a>
          <button className="btn fantasma peq" type="button" disabled={estado === "enviando"} onClick={() => void responder("no_llego")}>
            {BOTON_NO_LLEGO}
          </button>
        </div>
      )}
    </div>
  );
}
