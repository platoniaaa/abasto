import Link from "next/link";

import { llamarApi } from "../../../lib/api";
import {
  BAJADA_RECEPCION,
  BOTON_NO_LLEGO,
  BOTON_PARCIAL,
  ETIQUETA_LLEGO_EL,
  MAX_EN_INICIO,
  type PreguntaRecepcion,
  RUTA_POR_CONFIRMAR,
  TITULO_POR_CONFIRMAR,
  TITULO_RECEPCION,
  botonConfirmar,
  etiquetaDePedido,
  hoySantiago,
  rutaPregunta,
  textoAlertaFija,
} from "../../../lib/recepcion";
import { puedo } from "../../../lib/rol";

import { responderRecepcion } from "./acciones";

/** «¿Llegaron tus pedidos?» en Inicio (04 RF-COM-035): una pregunta por OC en camino cuya fecha de llegada ya llegó. Solo la ve
 * quien puede registrar recepciones; sin preguntas no dibuja nada. */
export async function PreguntasRecepcion() {
  const [r, puedeRecibir] = await Promise.all([
    llamarApi<{ preguntas: PreguntaRecepcion[] }>("/api/v1/recepciones/preguntas"),
    puedo("recepciones.registrar"),
  ]);
  if (!r.ok || !puedeRecibir || r.datos.preguntas.length === 0) return null;
  const preguntas = r.datos.preguntas;
  const resto = preguntas.length - MAX_EN_INICIO;
  return (
    <section className="tarjeta destacada mb" aria-labelledby="t-recepcion">
      <h2 id="t-recepcion">{TITULO_RECEPCION}</h2>
      <p className="sin-margen">{BAJADA_RECEPCION}</p>
      <ul className="lista-limpia mt">
        {preguntas.slice(0, MAX_EN_INICIO).map((p) => (
          <li className="fila-dato" key={p.orden_id}>
            <div>
              <strong>{p.texto}</strong>
              {p.alerta_fija && (
                <div>
                  <span className="chip">{textoAlertaFija(p.dias_sin_confirmar)}</span>
                </div>
              )}
            </div>
            <div className="acciones" role="group" aria-label={`Responder: ${p.texto}`}>
              <form action={responderRecepcion.bind(null, p.orden_id, p.revision, "completo")}>
                <label className="sec" htmlFor={`llego_${p.orden_id}`}>{ETIQUETA_LLEGO_EL}</label>{" "}
                <input
                  id={`llego_${p.orden_id}`}
                  name="llego_el"
                  type="date"
                  required
                  defaultValue={hoySantiago()}
                  max={hoySantiago()}
                  aria-label={etiquetaDePedido(ETIQUETA_LLEGO_EL, p)}
                />{" "}
                <button className="btn peq" type="submit" aria-label={etiquetaDePedido(botonConfirmar(p.tipo), p)}>
                  {botonConfirmar(p.tipo)}
                </button>
              </form>
              <Link className="btn sec2 peq" href={rutaPregunta(p.orden_id)} aria-label={etiquetaDePedido(BOTON_PARCIAL, p)}>
                {BOTON_PARCIAL}
              </Link>
              <form action={responderRecepcion.bind(null, p.orden_id, p.revision, "no_llego")}>
                <button className="btn fantasma peq" type="submit" aria-label={etiquetaDePedido(BOTON_NO_LLEGO, p)}>
                  {BOTON_NO_LLEGO}
                </button>
              </form>
            </div>
          </li>
        ))}
      </ul>
      {resto > 0 && (
        <p className="sec sin-margen mt">
          {resto === 1 ? "Hay 1 pedido más por confirmar" : `Hay ${resto} pedidos más por confirmar`}: los ves en <Link href={RUTA_POR_CONFIRMAR}>Órdenes</Link>, en «{TITULO_POR_CONFIRMAR}».
        </p>
      )}
    </section>
  );
}
