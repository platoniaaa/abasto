"use client";

import "./panel-abastin.css";

import { type FormEvent, useEffect, useRef, useState } from "react";

import { Abastin } from "../../componentes/abastin/Abastin";
import { GloboAbastin } from "../../componentes/abastin/GloboAbastin";
import { textoBotonAprobar } from "../../lib/planes";
import { LineaPremium } from "./abastin/LineaPremium";
import type { TarjetaRecepcion } from "../../lib/recepcion";
import { type PropuestaProveedor, TarjetaPropuestaProveedor } from "./proveedores/TarjetaPropuestaProveedor";
import { TarjetaPreguntaRecepcion } from "./TarjetaPreguntaRecepcion";

/** La tarjeta que dejó la herramienta `preparar_aprobacion`: aprobar es este botón, nunca el modelo (05 RF-ABA-145). */
type Aprobacion = { orden_id: string; revision?: number | null; numero_oc: number; proveedor: string; monto_total_clp_sin_iva: number; proveedor_tiene_correo: boolean };
type Mensaje = {
  autor: "persona" | "abastin";
  texto: string;
  aprobaciones?: Aprobacion[];
  propuestas?: PropuestaProveedor[];
  recepciones?: TarjetaRecepcion[];
};
type PropuestaCorta = { id: string; numero: number; estado: string; proveedor: string; monto_total_clp: number; correo_pedidos: string | null };
type BandejaCorta = { resumen: string; propuestas: PropuestaCorta[]; seguimiento: { id: string; numero: number; tipo: string; proveedor: string }[] };
/** Lo que la persona está mirando: un producto (detalle de sugerencia) o un proveedor que completa con ayuda (confianza T3). */
type Contexto = { codigo?: string; descripcion?: string; proveedor?: { id: string; nombre: string } };
export type Uso = { usado_usd: number; tope_usd: number; fraccion: number; aviso: boolean; alcanzado: boolean };
type Resumen = { id: string; titulo: string; ultima_actividad_en: string; mensajes: number };
type Respuesta = {
  disponible?: boolean;
  texto?: string;
  conversacion_id?: string | null;
  tope_alcanzado?: boolean;
  /** Ahora no cabe en el tope, sin haberlo alcanzado: otra pregunta en curso, o esta consulta es larga. No bloquea. */
  sin_cupo?: "en_curso" | "larga" | null;
  /** La misma pregunta, ya enviada, se está respondiendo: se espera y se manda otra vez con su id. */
  respondiendo?: boolean;
  uso?: Uso | null;
  aprobaciones?: Aprobacion[];
  propuestas_proveedor?: PropuestaProveedor[];
  /** Las tarjetas «¿Llegó el pedido?» (04 RF-COM-035): responde la persona con sus botones. */
  preguntas_recepcion?: TarjetaRecepcion[];
  error?: { mensaje?: string };
};

const clp = (n: number) => `$${Math.round(n).toLocaleString("es-CL")}`;

/** Más que el plazo de la API para una pregunta (180 s), sin pasar su límite de preguntas por minuto. */
const ESPERAS = 20;
const ENTRE_ESPERAS_MS = 10_000;
const ESTADO_CORTADA = 504;
const SIGUE: Respuesta = { sin_cupo: "en_curso", texto: "Todavía estoy revisando tu pregunta. Vuelve a enviarla en un momento para ver la respuesta." };

/** Envía la pregunta y, si el servidor corta la espera o la API la sigue respondiendo, la pide de nuevo con su mismo id. `null` si
 * ya no se espera. */
async function pedir(cuerpo: object, seEspera: () => boolean): Promise<Respuesta | null> {
  for (let espera = 0; ; espera += 1) {
    const r = await fetch("/flujo/abastin", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) });
    const datos = r.status === ESTADO_CORTADA ? SIGUE : ((await r.json()) as Respuesta);
    if (!seEspera()) return null;
    if ((datos !== SIGUE && !datos.respondiendo) || espera >= ESPERAS) return datos;
    await new Promise((seguir) => setTimeout(seguir, ENTRE_ESPERAS_MS));
    if (!seEspera()) return null;
  }
}

const EVENTO = "abrir-abastin";
const SUGERIDAS = ["¿Qué me propones comprar hoy?", "¿Qué productos están en riesgo de quiebre?", "¿Hay órdenes atrasadas?", "¿Llegaron mis pedidos?"];
const SUGERIDAS_PRODUCTO = ["¿Por qué este número?", "¿Qué es el nivel objetivo?"];
const SUGERIDAS_PROVEEDOR = ["Ayúdame a completar sus datos", "¿Qué datos le faltan?"];

function sugeridasDe(contexto: Contexto | null): string[] {
  if (contexto?.proveedor) return SUGERIDAS_PROVEEDOR;
  return contexto?.codigo ? SUGERIDAS_PRODUCTO : SUGERIDAS;
}

export function abrirAbastin(contexto?: Contexto) {
  window.dispatchEvent(new CustomEvent<Contexto | undefined>(EVENTO, { detail: contexto }));
}

export function BotonAbastin({ codigo, descripcion }: { codigo: string; descripcion: string }) {
  return (
    <button className="btn fantasma" type="button" onClick={() => abrirAbastin({ codigo, descripcion })}>
      Preguntar a Abasto
    </button>
  );
}

function TarjetaAprobacion({ a, envia }: { a: Aprobacion; envia: boolean }) {
  const [estado, setEstado] = useState<"lista" | "enviando" | "hecha">("lista");
  const [mensaje, setMensaje] = useState<string | null>(null);
  async function dale() {
    if (a.revision == null) {
      setMensaje("Esta tarjeta es de una conversación anterior. Ábrela en Órdenes para revisarla y aprobarla.");
      return;
    }
    setEstado("enviando");
    try {
      const r = await fetch(`/flujo/abastin/propuestas/${a.orden_id}/aprobar`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ revision: a.revision }),
      });
      const datos = (await r.json()) as { mensaje?: string; error?: { mensaje?: string } };
      setMensaje(datos.mensaje ?? datos.error?.mensaje ?? "No pude aprobarla.");
      setEstado(r.ok ? "hecha" : "lista");
    } catch {
      setMensaje("No pude conectarme. Prueba de nuevo.");
      setEstado("lista");
    }
  }
  return (
    <div className="aba-tarjeta" role="group" aria-label={`Aprobar la OC N° ${a.numero_oc}`}>
      <strong>
        OC N° {a.numero_oc} a {a.proveedor}
      </strong>
      <div className="sec">
        Total neto {clp(a.monto_total_clp_sin_iva)}.{a.proveedor_tiene_correo ? "" : " Falta el correo del proveedor."}
      </div>
      {mensaje && <p className="sin-margen">{mensaje}</p>}
      {estado !== "hecha" && (
        <button className="btn peq mt" type="button" disabled={estado === "enviando"} onClick={() => void dale()}>
          {textoBotonAprobar(envia)}
        </button>
      )}
    </div>
  );
}

function Propone() {
  const [bandeja, setBandeja] = useState<BandejaCorta | null>(null);
  const [falla, setFalla] = useState(false);
  useEffect(() => {
    fetch("/flujo/abastin/propuestas")
      .then(async (r) => (r.ok ? setBandeja((await r.json()) as BandejaCorta) : setFalla(true)))
      .catch(() => setFalla(true));
  }, []);
  if (falla) return <p className="sec">No pude traer las propuestas.</p>;
  if (!bandeja) return <p className="revisando">Buscando lo que te propongo…</p>;
  const listas = bandeja.propuestas.filter((p) => p.estado === "borrador" || p.estado === "por_aprobar");
  const atrasadas = bandeja.seguimiento.filter((s) => s.tipo === "atrasada");
  return (
    <>
      <p>
        <strong>{bandeja.resumen}</strong>
      </p>
      <ul className="lista-limpia">
        {listas.map((p) => (
          <li key={p.id} className="fila-dato">
            <span>
              OC N° {p.numero} a {p.proveedor}
            </span>
            <span>{clp(p.monto_total_clp)}</span>
          </li>
        ))}
      </ul>
      {atrasadas.length > 0 && <p className="sec">{atrasadas.map((s) => `La OC N° ${s.numero} a ${s.proveedor} está atrasada.`).join(" ")}</p>}
      <a className="btn sec2 peq mt" href="/abastin">
        Revisar y aprobar en la bandeja
      </a>
    </>
  );
}

/** Cuando se acaba lo del mes, en simple: sin montos ni «uso de IA». Con Premium ya contratado no se le ofrece Premium. */
export function textoTopeAlcanzado(conPremium: boolean): string {
  return conPremium
    ? "Abasto ya respondió todas las consultas de este mes. Vuelve el día 1 para seguir conversando."
    : "Abasto ya respondió todas las consultas de este mes. Vuelve el día 1 o pasa a Premium para seguir conversando.";
}

export const TEXTO_QUEDA_POCO = "Te queda poco de Abasto este mes.";

export function textoDeUso(uso: Uso, conPremium: boolean): string | null {
  if (uso.alcanzado) return textoTopeAlcanzado(conPremium);
  if (uso.aviso) return TEXTO_QUEDA_POCO;
  return null;
}

/** El aviso guardado de una conversación vieja que habla del tope en dólares se cuenta en simple. */
function sinMontos(texto: string, conPremium: boolean): string {
  return /\bUSD\b/.test(texto) ? textoTopeAlcanzado(conPremium) : texto;
}

const fechaHora = (iso: string) =>
  new Date(iso).toLocaleString("es-CL", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", timeZone: "America/Santiago" });

export function PanelAbastin({
  avisoInicial,
  usoInicial,
  enviaPedidos = true,
}: {
  avisoInicial: string | null;
  usoInicial: Uso | null;
  /** El plan deja que Abasto envíe el pedido al proveedor (Premium); en Gratis el botón solo aprueba. */
  enviaPedidos?: boolean;
}) {
  const [abierto, setAbierto] = useState(false);
  const [pestana, setPestana] = useState<"conversacion" | "conversaciones" | "propone">("conversacion");
  const [contexto, setContexto] = useState<Contexto | null>(null);
  const [conversacionId, setConversacionId] = useState<string | null>(null);
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const [guardadas, setGuardadas] = useState<Resumen[] | null>(null);
  const [revisando, setRevisando] = useState(false);
  const [aviso, setAviso] = useState(avisoInicial);
  const [uso, setUso] = useState<Uso | null>(usoInicial);
  const [texto, setTexto] = useState("");
  const [proponeNueva, setProponeNueva] = useState(false);
  const conversacion = useRef<HTMLDivElement>(null);
  /** La pregunta que quedó sin respuesta: al reintentarla lleva el mismo id, y la API ni la duplica ni la cobra otra vez. */
  const sinResponder = useRef<{ texto: string; id: string } | null>(null);

  useEffect(() => {
    const abrir = (e: Event) => {
      const detalle = (e as CustomEvent<Contexto | undefined>).detail;
      if (detalle?.proveedor) {
        // Completar un proveedor abre su propia conversación (de puesta en marcha): no sigue la que estaba abierta.
        sinResponder.current = null;
        setConversacionId(null);
        setMensajes([]);
        setPestana("conversacion");
      }
      if (detalle) setContexto(detalle);
      setAbierto(true);
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") setAbierto(false);
    };
    window.addEventListener(EVENTO, abrir);
    window.addEventListener("keydown", escape);
    return () => {
      window.removeEventListener(EVENTO, abrir);
      window.removeEventListener("keydown", escape);
    };
  }, []);

  useEffect(() => {
    conversacion.current?.scrollTo(0, conversacion.current.scrollHeight);
  }, [mensajes, revisando]);

  async function verConversaciones() {
    setPestana("conversaciones");
    try {
      const r = await fetch("/flujo/abastin/conversaciones");
      setGuardadas(r.ok ? ((await r.json()) as Resumen[]) : []);
    } catch {
      setGuardadas([]);
    }
  }

  async function retomar(id: string) {
    const r = await fetch(`/flujo/abastin/conversaciones/${id}`);
    if (!r.ok) return;
    const datos = (await r.json()) as { mensajes: { rol: string; texto: string }[] };
    sinResponder.current = null;
    setRevisando(false);
    setConversacionId(id);
    setContexto(null);
    setMensajes(datos.mensajes.map((m) => ({ autor: m.rol === "usuario" ? "persona" : "abastin", texto: m.rol === "usuario" ? m.texto : sinMontos(m.texto, enviaPedidos) })));
    setPestana("conversacion");
  }

  function nueva() {
    sinResponder.current = null;
    setRevisando(false);
    setConversacionId(null);
    setMensajes([]);
    if (proponeNueva) setAviso(null);
    setProponeNueva(false);
    setPestana("conversacion");
  }

  async function preguntar(pregunta: string) {
    const lista: Mensaje[] = [...mensajes, { autor: "persona", texto: pregunta }];
    const id = sinResponder.current?.texto === pregunta ? sinResponder.current.id : crypto.randomUUID();
    sinResponder.current = { texto: pregunta, id };
    setMensajes(lista);
    setTexto("");
    setProponeNueva(false);
    setRevisando(true);
    try {
      const cuerpo = {
        texto: pregunta,
        conversacion_id: conversacionId,
        producto: contexto?.codigo,
        proveedor_id: contexto?.proveedor?.id,
        mensaje_cliente_id: id,
      };
      const datos = await pedir(cuerpo, () => sinResponder.current?.id === id);
      if (datos === null) return;
      if (datos.uso) setUso(datos.uso);
      if (datos.conversacion_id) setConversacionId(datos.conversacion_id);
      if (datos.disponible === false) {
        setAviso(datos.texto ?? "Abasto no está disponible.");
        setMensajes(mensajes);
      } else if (datos.tope_alcanzado) {
        // El texto de la API trae el tope en dólares: al cliente se le dice en simple.
        setAviso(textoTopeAlcanzado(enviaPedidos));
        setMensajes(mensajes);
      } else if (datos.sin_cupo) {
        setAviso(datos.texto ?? "Ahora no pude responder. Prueba de nuevo en un momento.");
        setMensajes(mensajes);
        setTexto(pregunta);
        // En una conversación sin historia, empezar otra no haría más corta la pregunta.
        setProponeNueva(datos.sin_cupo === "larga" && mensajes.length > 0);
      } else {
        setAviso(null);
        if (!datos.error) sinResponder.current = null;
        setMensajes([
          ...lista,
          {
            autor: "abastin",
            texto: datos.texto ?? datos.error?.mensaje ?? "No pude responder.",
            aprobaciones: datos.aprobaciones,
            propuestas: datos.propuestas_proveedor,
            recepciones: datos.preguntas_recepcion,
          },
        ]);
      }
    } catch {
      if (sinResponder.current?.id !== id) return;
      setAviso("No pude conectarme. Prueba de nuevo.");
      setMensajes(mensajes);
      setTexto(pregunta);
    } finally {
      // Si ya se dejó de esperar, otra pregunta puede estar en curso.
      if (sinResponder.current === null || sinResponder.current.id === id) setRevisando(false);
    }
  }

  function enviar(e: FormEvent) {
    e.preventDefault();
    if (texto.trim() && !revisando) void preguntar(texto.trim());
  }

  if (!abierto) return null;
  const dichas = mensajes.filter((m) => m.autor === "persona").map((m) => m.texto);
  const sugeridas = sugeridasDe(contexto).filter((t) => !dichas.includes(t));
  const avisoUso = uso ? textoDeUso(uso, enviaPedidos) : null;
  // Premium se nombra una vez: bajo la primera orden que, en Gratis, Abasto deja aprobada sin enviar.
  const conPremium = enviaPedidos ? -1 : mensajes.findIndex((m) => (m.aprobaciones?.length ?? 0) > 0);
  const bloqueado = uso?.alcanzado ?? false;
  return (
    <>
      <button className="velo" type="button" aria-label="Cerrar Abasto" onClick={() => setAbierto(false)} />
      <aside className="panel-aba" id="panel-aba" role="dialog" aria-modal="true" aria-labelledby="aba-titulo">
        <header>
          <Abastin tamano="s" alt="" />
          <h2 id="aba-titulo">Abasto</h2>
          <button className="btn peq" type="button" onClick={() => setAbierto(false)}>
            Cerrar
          </button>
        </header>
        <div className="tabs" role="tablist" aria-label="Secciones de Abasto">
          <button type="button" role="tab" aria-selected={pestana === "conversacion"} onClick={() => setPestana("conversacion")}>
            Ahora
          </button>
          <button type="button" role="tab" aria-selected={pestana === "conversaciones"} onClick={() => void verConversaciones()}>
            Historial
          </button>
          <button type="button" role="tab" aria-selected={pestana === "propone"} onClick={() => setPestana("propone")}>
            Lo que te propone
          </button>
        </div>
        <div className="meta">
          Leo tus datos y te propongo órdenes. Nada se aprueba ni se envía sin que tú aprietes el botón. Tus conversaciones quedan guardadas y solo tú las ves.
        </div>
        {pestana === "propone" ? (
          <div className="conv" role="tabpanel" aria-label="Lo que Abasto te trae">
            <Propone />
          </div>
        ) : pestana === "conversaciones" ? (
          <div className="conv" role="tabpanel" aria-label="Conversaciones guardadas">
            <button className="btn sec2 peq mb" type="button" onClick={nueva}>
              Nueva conversación
            </button>
            {guardadas === null && <p className="revisando">Buscando tus conversaciones…</p>}
            {guardadas?.length === 0 && <p className="sec">Todavía no tienes conversaciones guardadas.</p>}
            <ul className="lista-limpia">
              {guardadas?.map((c) => (
                <li key={c.id} className="fila-dato">
                  <button className="link-boton" type="button" onClick={() => void retomar(c.id)}>
                    {c.titulo}
                  </button>
                  <span className="sec">{fechaHora(c.ultima_actividad_en)}</span>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <>
            <div className="conv" ref={conversacion} aria-live="polite" role="tabpanel" aria-label="Conversación">
              {(aviso || avisoUso) && (
                <div className="aviso alerta" role="status">
                  <p>{aviso ?? avisoUso}</p>
                  {bloqueado && !enviaPedidos && (
                    <p>
                      <a href="/plan">Ver los planes</a>
                    </p>
                  )}
                  {proponeNueva && (
                    <button className="btn sec2 peq mt" type="button" onClick={nueva}>
                      Empezar una conversación nueva
                    </button>
                  )}
                </div>
              )}
              <div className="panel-aba__saludo">
                <GloboAbastin titulo="Hola, soy Abasto, tu comprador digital.">
                  <p>
                    {contexto?.proveedor
                      ? `Te ayudo a completar los datos de ${contexto.proveedor.nombre}. Te pregunto lo que falta y, antes de guardar, te muestro todo para que lo confirmes.`
                      : contexto?.descripcion
                        ? `Veo que estás mirando ${contexto.descripcion}. ¿Qué quieres saber?`
                        : "Pregúntame qué comprar, qué está por quebrarse o cómo van tus pedidos."}
                  </p>
                </GloboAbastin>
              </div>
              {mensajes.map((m, i) =>
                m.autor === "persona" ? (
                  <div className="msg yo" key={i}>
                    <span className="oculto-visual">Tú: </span>
                    {m.texto}
                  </div>
                ) : (
                  // Abasto responde con la misma voz con que saluda: su avatar y su globo.
                  <div className="msg-aba" key={i}>
                    <GloboAbastin>
                      <span className="oculto-visual">Abasto: </span>
                      <p className="msg-aba__texto">{m.texto}</p>
                      {m.aprobaciones?.map((a) => (
                        <TarjetaAprobacion key={a.orden_id} a={a} envia={enviaPedidos} />
                      ))}
                      {i === conPremium && <LineaPremium />}
                      {m.propuestas?.map((p) => (
                        <TarjetaPropuestaProveedor key={`${p.proveedor_id}-${p.revision}-${i}`} p={p} />
                      ))}
                      {m.recepciones?.map((p) => (
                        <TarjetaPreguntaRecepcion key={`${p.orden_id}-${p.revision}-${i}`} p={p} />
                      ))}
                    </GloboAbastin>
                  </div>
                ),
              )}
              {revisando && (
                <p className="revisando" role="status">
                  Abasto está revisando tus datos…
                </p>
              )}
            </div>
            <div className="sugeridas" aria-label="Preguntas sugeridas">
              {sugeridas.map((t) => (
                <button key={t} type="button" disabled={revisando || bloqueado} onClick={() => void preguntar(t)}>
                  {t}
                </button>
              ))}
            </div>
            <form className="escribir" onSubmit={enviar}>
              <label className="oculto-visual" htmlFor="aba-txt">
                Escribe tu pregunta
              </label>
              <textarea id="aba-txt" maxLength={2000} placeholder="Escribe tu pregunta…" value={texto} disabled={bloqueado} onChange={(e) => setTexto(e.target.value)} />
              <button className="btn" type="submit" disabled={revisando || bloqueado}>
                Enviar
              </button>
            </form>
          </>
        )}
      </aside>
    </>
  );
}
