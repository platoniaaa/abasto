"use client";

import { useState } from "react";

import { PREGUNTAS_PEDIDO } from "./ejemplo";

/** Las preguntas sobre el látex del pedido, con sus respuestas ya escritas: es un ejemplo, no habla con la IA. */
export function Charla() {
  const [elegida, setElegida] = useState(0);
  return (
    <div>
      <div className="pt-charla__preguntas" role="group" aria-label="Preguntas de ejemplo sobre el látex">
        {PREGUNTAS_PEDIDO.map((p, i) => (
          <button key={p.pregunta} type="button" aria-pressed={i === elegida} aria-controls="pt-respuesta" onClick={() => setElegida(i)}>
            {p.pregunta}
          </button>
        ))}
      </div>
      <div className="pt-charla__respuesta">
        <div className="pt-firma">
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
          <img src="/portada/simbolo.webp" width={128} height={128} alt="" />
          <strong>Abasto</strong>
          <span>Respuesta de ejemplo</span>
        </div>
        <p id="pt-respuesta" aria-live="polite" aria-atomic="true">
          {PREGUNTAS_PEDIDO[elegida]?.respuesta}
        </p>
      </div>
    </div>
  );
}
