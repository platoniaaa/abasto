"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";

type Mensaje = { autor: "persona" | "abastin"; texto: string };
type Contexto = { codigo: string; descripcion: string };

const EVENTO = "abrir-abastin";
const SUGERIDAS = ["¿Qué debería comprar hoy?", "¿Qué productos están en riesgo de quiebre?", "¿Cómo van mis órdenes?"];
const SUGERIDAS_PRODUCTO = ["¿Por qué este número?", "¿Qué es el nivel objetivo?"];

export function abrirAbastin(contexto?: Contexto) {
  window.dispatchEvent(new CustomEvent<Contexto | undefined>(EVENTO, { detail: contexto }));
}

export function BotonAbastin({ codigo, descripcion }: Contexto) {
  return (
    <button className="btn fantasma" type="button" onClick={() => abrirAbastin({ codigo, descripcion })}>
      Preguntar a Abastin
    </button>
  );
}

export function PanelAbastin({ avisoInicial }: { avisoInicial: string | null }) {
  const [abierto, setAbierto] = useState(false);
  const [contexto, setContexto] = useState<Contexto | null>(null);
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const [revisando, setRevisando] = useState(false);
  const [aviso, setAviso] = useState(avisoInicial);
  const [texto, setTexto] = useState("");
  const conversacion = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const abrir = (e: Event) => {
      const detalle = (e as CustomEvent<Contexto | undefined>).detail;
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

  async function preguntar(pregunta: string) {
    const lista: Mensaje[] = [...mensajes, { autor: "persona", texto: pregunta }];
    setMensajes(lista);
    setTexto("");
    setRevisando(true);
    try {
      const r = await fetch("/flujo/abastin", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mensajes: lista.slice(-40), producto: contexto?.codigo }),
      });
      const datos = (await r.json()) as { disponible?: boolean; texto?: string; error?: { mensaje?: string } };
      if (datos.disponible === false) {
        setAviso(datos.texto ?? "Abastin no está disponible.");
        setMensajes(mensajes);
      } else {
        setAviso(null);
        setMensajes([...lista, { autor: "abastin", texto: datos.texto ?? datos.error?.mensaje ?? "No pude responder." }]);
      }
    } catch {
      setAviso("No pude conectarme. Prueba de nuevo.");
    } finally {
      setRevisando(false);
    }
  }

  function enviar(e: FormEvent) {
    e.preventDefault();
    if (texto.trim() && !revisando) void preguntar(texto.trim());
  }

  if (!abierto) return null;
  const dichas = mensajes.filter((m) => m.autor === "persona").map((m) => m.texto);
  const sugeridas = (contexto ? SUGERIDAS_PRODUCTO : SUGERIDAS).filter((t) => !dichas.includes(t));
  return (
    <>
      <button className="velo" type="button" aria-label="Cerrar Abastin" onClick={() => setAbierto(false)} />
      <aside className="panel-aba" id="panel-aba" role="dialog" aria-modal="true" aria-labelledby="aba-titulo">
        <header>
          <span className="simbolo" aria-hidden="true">
            {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
            <img src="/marca/abasto-logo-simbolo-transparente.png" alt="" width={30} height={30} />
          </span>
          <h2 id="aba-titulo">Abastin</h2>
          <button className="btn peq" type="button" onClick={() => setAbierto(false)}>
            Cerrar
          </button>
        </header>
        <div className="meta">Solo leo tus datos: no guardo nada. Los números vienen del cálculo de Abasto.</div>
        <div className="conv" ref={conversacion} aria-live="polite">
          {aviso && (
            <div className="aviso alerta" role="status">
              <p>{aviso}</p>
            </div>
          )}
          <div className="msg aba">
            <span className="quien">Abastin</span>
            <p>
              Hola, soy Abastin, el asistente de IA de Abasto.
              {contexto ? ` Veo que estás mirando ${contexto.descripcion}. ¿Qué quieres saber?` : " ¿En qué te ayudo?"}
            </p>
          </div>
          {mensajes.map((m, i) =>
            m.autor === "persona" ? (
              <div className="msg yo" key={i}>
                <span className="oculto-visual">Tú: </span>
                {m.texto}
              </div>
            ) : (
              <div className="msg aba" key={i}>
                <span className="quien">Abastin</span>
                <p>{m.texto}</p>
              </div>
            ),
          )}
          {revisando && (
            <p className="revisando" role="status">
              Abastin está revisando tus datos…
            </p>
          )}
        </div>
        <div className="sugeridas" aria-label="Preguntas sugeridas">
          {sugeridas.map((t) => (
            <button key={t} type="button" disabled={revisando} onClick={() => void preguntar(t)}>
              {t}
            </button>
          ))}
        </div>
        <form className="escribir" onSubmit={enviar}>
          <label className="oculto-visual" htmlFor="aba-txt">
            Escribe tu pregunta
          </label>
          <textarea id="aba-txt" maxLength={2000} placeholder="Escribe tu pregunta…" value={texto} onChange={(e) => setTexto(e.target.value)} />
          <button className="btn" type="submit" disabled={revisando}>
            Enviar
          </button>
        </form>
      </aside>
    </>
  );
}
