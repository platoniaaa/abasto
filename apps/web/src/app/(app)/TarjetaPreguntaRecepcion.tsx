"use client";

import { useRef, useState } from "react";

import {
  BOTON_NO_LLEGO,
  BOTON_PARCIAL,
  ENLACE_SEGUIMIENTO,
  ETIQUETA_LLEGO_EL,
  RUTA_SEGUIMIENTO,
  type RespuestaRecepcion,
  type TarjetaRecepcion,
  botonConfirmar,
  hoySantiago,
  mananaSantiago,
  nombreLinea,
  textoAlertaFija,
} from "../../lib/recepcion";

type Tipo = "completo" | "parcial" | "no_llego";

const numero = (valor: number) => valor.toLocaleString("es-CL", { maximumFractionDigits: 4 });

/** La tarjeta «¿Llegó el pedido?» que dejó la herramienta `ver_preguntas_recepcion` (04 RF-COM-035). Abasto no registra nada:
 * la persona responde aquí mismo, sin salir del chat. «Llegó completo» con el día en que llegó; «Llegó parcial» con lo que llegó
 * de cada producto (lo escribe la persona); «No ha llegado» con una fecha nueva opcional. */
export function TarjetaPreguntaRecepcion({ p }: { p: TarjetaRecepcion }) {
  const [estado, setEstado] = useState<"lista" | "enviando" | "hecha">("lista");
  const [abierta, setAbierta] = useState<"parcial" | "no_llego" | null>(null);
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [seguimiento, setSeguimiento] = useState(false);
  const [llegoEl, setLlegoEl] = useState(hoySantiago);
  const [fechaNueva, setFechaNueva] = useState("");
  const [cantidades, setCantidades] = useState<Record<string, string>>({});
  // Una clave por respuesta: si la red falla y la persona aprieta otra vez lo mismo, la API no registra dos veces. Si cambia
  // una fecha o una cantidad, la clave se renueva (ya es otra respuesta).
  const claves = useRef<Record<Tipo, string>>({ completo: crypto.randomUUID(), parcial: crypto.randomUUID(), no_llego: crypto.randomUUID() });
  const renovar = (...tipos: Tipo[]) => {
    for (const tipo of tipos) claves.current[tipo] = crypto.randomUUID();
  };

  async function responder(respuesta: Tipo) {
    const cuerpo: Record<string, unknown> = { revision: p.revision, respuesta, clave: claves.current[respuesta] };
    if (respuesta !== "no_llego") cuerpo.fecha_recepcion = llegoEl;
    if (respuesta === "parcial") {
      cuerpo.lineas = p.lineas.flatMap((l) => {
        const cantidad = (cantidades[l.linea_id] ?? "").trim();
        return cantidad ? [{ linea_id: l.linea_id, cantidad }] : [];
      });
    }
    if (respuesta === "no_llego" && fechaNueva) cuerpo.fecha_nueva = fechaNueva;
    setEstado("enviando");
    try {
      const r = await fetch(`/flujo/recepciones/${p.orden_id}/responder`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(cuerpo),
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

  const id = (campo: string) => `${campo}-${p.orden_id}`;
  const enviando = estado === "enviando";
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
        <>
          <div className="campo mt">
            <label htmlFor={id("llego")}>{ETIQUETA_LLEGO_EL}</label>
            <input
              id={id("llego")}
              type="date"
              value={llegoEl}
              max={hoySantiago()}
              onChange={(e) => {
                setLlegoEl(e.target.value);
                renovar("completo", "parcial");
              }}
            />
          </div>
          <div className="acciones-fila mt">
            <button className="btn peq" type="button" disabled={enviando} onClick={() => void responder("completo")}>
              {botonConfirmar(p.tipo)}
            </button>
            <button className="btn sec2 peq" type="button" aria-expanded={abierta === "parcial"} onClick={() => setAbierta(abierta === "parcial" ? null : "parcial")}>
              {BOTON_PARCIAL}
            </button>
            <button className="btn fantasma peq" type="button" aria-expanded={abierta === "no_llego"} onClick={() => setAbierta(abierta === "no_llego" ? null : "no_llego")}>
              {BOTON_NO_LLEGO}
            </button>
          </div>
          {abierta === "parcial" && (
            <form
              className="mt"
              aria-label={BOTON_PARCIAL}
              onSubmit={(e) => {
                e.preventDefault();
                void responder("parcial");
              }}
            >
              {p.lineas.map((l) => (
                <div className="campo" key={l.linea_id}>
                  <label htmlFor={id(`parcial-${l.linea_id}`)}>
                    {nombreLinea(l)}: llegaron
                  </label>
                  <input
                    id={id(`parcial-${l.linea_id}`)}
                    type="number"
                    min={0}
                    max={l.saldo_por_llegar}
                    step="any"
                    value={cantidades[l.linea_id] ?? ""}
                    aria-describedby={id(`faltaban-${l.linea_id}`)}
                    onChange={(e) => {
                      setCantidades({ ...cantidades, [l.linea_id]: e.target.value });
                      renovar("parcial");
                    }}
                  />
                  <p className="sec sin-margen" id={id(`faltaban-${l.linea_id}`)}>
                    Faltaban {numero(l.saldo_por_llegar)} {l.unidad}
                  </p>
                </div>
              ))}
              <button className="btn sec2 peq mt" type="submit" disabled={enviando}>
                Guardar lo que llegó
              </button>
            </form>
          )}
          {abierta === "no_llego" && (
            <form
              className="mt"
              aria-label={BOTON_NO_LLEGO}
              onSubmit={(e) => {
                e.preventDefault();
                void responder("no_llego");
              }}
            >
              <div className="campo">
                <label htmlFor={id("fecha-nueva")}>¿Cuándo crees que llega? (opcional)</label>
                <input
                  id={id("fecha-nueva")}
                  type="date"
                  value={fechaNueva}
                  min={mananaSantiago()}
                  onChange={(e) => {
                    setFechaNueva(e.target.value);
                    renovar("no_llego");
                  }}
                />
              </div>
              <button className="btn sec2 peq mt" type="submit" disabled={enviando}>
                Guardar
              </button>
            </form>
          )}
        </>
      )}
    </div>
  );
}
