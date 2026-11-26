"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";

import { PASO_PROVEEDORES, type Pregunta, PREGUNTAS } from "./catalogo";

const POR_PROVEEDOR = PREGUNTAS.filter((p) => p.porProveedor).map((p) => p.codigo);
import { confirmar, terminar } from "./acciones";
import { ConectarWhatsapp } from "../abastin/ConectarWhatsapp";

type Valor = Record<string, string | number>;

function textoDe(p: Pregunta, valor: Valor): string {
  return p.campos
    .filter((c) => valor[c.nombre] !== undefined && valor[c.nombre] !== "")
    .map((c) => c.opciones?.find(([v]) => v === valor[c.nombre])?.[1] ?? String(valor[c.nombre]))
    .join(" · ");
}

export function Conversacion({ respuestas, empresa, ofrecerWhatsapp = false }: { respuestas: Record<string, Valor>; empresa: string | null; ofrecerWhatsapp?: boolean }) {
  const router = useRouter();
  const [guardadas, setGuardadas] = useState(respuestas);
  const [saltadas, setSaltadas] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [whatsappOmitido, setWhatsappOmitido] = useState(false);
  const redaccion = (p: Pregunta) => (empresa === null ? (p.textoSinNombre ?? p.texto) : p.texto);
  const pendientes = PREGUNTAS.filter((p) => !guardadas[p.codigo] && !saltadas.includes(p.codigo));
  const actual = pendientes[0];
  const respondidas = PREGUNTAS.filter((p) => guardadas[p.codigo] || saltadas.includes(p.codigo));

  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const datos = new FormData(e.currentTarget);
    const valor: Valor = {};
    for (const c of actual.campos) {
      const v = String(datos.get(c.nombre) ?? "").trim();
      if (v !== "") valor[c.nombre] = c.tipo === "numero" ? Number(v) : v;
    }
    setEnviando(true);
    const fallo = await confirmar(actual.codigo, valor);
    setEnviando(false);
    setError(fallo);
    if (!fallo) setGuardadas({ ...guardadas, [actual.codigo]: valor });
  }

  async function finalizar(destino: string, omitir: boolean) {
    await terminar(omitir);
    router.push(destino);
  }

  return (
    <div className="ancho-chat arranque">
      <div className="encabezado">
        <div>
          <h1>Configuración inicial</h1>
          <p className="sec sin-margen">Pregunta {Math.min(respondidas.length + 1, PREGUNTAS.length)} de {PREGUNTAS.length} · Nada se guarda hasta que confirmas.</p>
        </div>
        <div className="der"><button className="btn fantasma peq" type="button" onClick={() => void finalizar("/datos", true)}>Seguir después</button></div>
      </div>
      <progress className="progreso" max={PREGUNTAS.length} value={respondidas.length} aria-label="Avance" />
      <div className="msg aba">
        <span className="quien">Abastín</span>
        <p>Sigamos: te hago unas preguntas para dejar {empresa ?? "tu empresa"} lista. Si no sabes algo, sáltala: uso un valor por defecto y lo puedes cambiar después.</p>
      </div>
      {respondidas.slice(-3).map((p) => (
        <div key={p.codigo} className="arranque">
          <div className="msg aba"><span className="quien">Abastín</span><p>{redaccion(p)}</p></div>
          <div className="msg yo">{guardadas[p.codigo] ? textoDe(p, guardadas[p.codigo]) : p.porProveedor ? "Lo completo en la ficha de cada proveedor." : `Lo salto. ${p.siNoResponde}`}</div>
        </div>
      ))}
      {actual?.porProveedor ? (
        <div className="arranque">
          <div className="msg aba"><span className="quien">Abastín</span><p>{PASO_PROVEEDORES}</p></div>
          <div className="acciones-fila">
            <Link className="btn" href="/proveedores">Completar mis proveedores</Link>
            <button className="btn fantasma" type="button" onClick={() => setSaltadas([...saltadas, ...POR_PROVEEDOR])}>Seguir con las otras preguntas</button>
          </div>
        </div>
      ) : actual ? (
        <>
          <div className="msg aba"><span className="quien">Abastín</span><p>{redaccion(actual)}</p></div>
          <form className="propuesta form-col" key={actual.codigo} onSubmit={enviar}>
            {actual.campos.map((c) => (
              <div className="campo" key={c.nombre}>
                <label htmlFor={c.nombre}>{c.etiqueta}</label>
                {c.tipo === "opciones" ? (
                  <select id={c.nombre} name={c.nombre} required={!c.opcional} defaultValue="">
                    <option value="" disabled>Elige una opción</option>
                    {c.opciones?.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
                  </select>
                ) : (
                  <input id={c.nombre} name={c.nombre} type={c.tipo === "numero" ? "number" : "text"} min={0} required={!c.opcional} defaultValue={c.nombre === "nombre_fantasia" ? (empresa ?? undefined) : undefined} />
                )}
              </div>
            ))}
            {error && <div className="error-campo" role="alert">{error}</div>}
            <div className="acciones-fila">
              <button className="btn" type="submit" disabled={enviando}>Confirmar</button>
              <button className="btn fantasma" type="button" onClick={() => { setError(null); setSaltadas([...saltadas, actual.codigo]); }}>Saltar</button>
            </div>
          </form>
        </>
      ) : (
        <>
          {ofrecerWhatsapp && !whatsappOmitido && (
            <div className="arranque paso-whatsapp">
              <div className="msg aba">
                <span className="quien">Abastín</span>
                <p>Una última cosa, opcional: conecta tu WhatsApp para aprobar pedidos desde el celular. Te aviso ahí cuando tenga una orden lista y respondes con un botón.</p>
              </div>
              <div className="propuesta form-col">
                <ConectarWhatsapp conectado={false} id="ob-wsp" />
                <div><button className="btn fantasma" type="button" onClick={() => setWhatsappOmitido(true)}>Ahora no</button></div>
              </div>
            </div>
          )}
          <div className="msg aba"><span className="quien">Abastín</span><p>Listo, ya tengo lo que necesito. Ahora sube tus planillas y calculo tus primeras sugerencias.</p></div>
          <div><button className="btn" type="button" onClick={() => void finalizar("/datos", false)}>Subir mis datos</button></div>
        </>
      )}
    </div>
  );
}
