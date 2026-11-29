// Solo ambiente local: la bandeja simulada de WhatsApp (05 §3.15.2). Muestra lo que Abastín le «mandó» a esta persona y deja
// responder «dale» o «no», que pasa por la misma ruta y los mismos controles que el enlace real.
// TODO(definitiva): sale cuando exista WhatsApp Business Cloud API; la respuesta llegará por el webhook firmado.
import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";

import { responderEnlace } from "../../abastin/acciones";
import { simularMensajeWhatsapp } from "../../abastin/acciones_canales";

export const metadata: Metadata = { title: "Prueba de WhatsApp" };

type Mensaje = { id: string; creado_en: string; nombre: string; texto: string; enlace: string; token: string; canal: "whatsapp" | "teams" };

export default async function BandejaWhatsApp({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string; texto?: string }> }) {
  if (process.env.ABASTO_AMBIENTE !== "local") notFound();
  const { error, ok, texto } = await searchParams;
  const r = await llamarApi<Mensaje[]>("/api/v1/dev/whatsapp");
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  return (
    <>
      <h1>WhatsApp y Teams simulados</h1>
      <p className="sec"><strong>Solo ambiente local.</strong> Aquí ves los mensajes que Abastín te enviaría por WhatsApp o Teams.</p>
      {error && <Aviso variante="error">{error}</Aviso>}
      {ok && <Aviso variante="exito">{ok}</Aviso>}
      <section className="tarjeta mb" aria-labelledby="t-simular">
        <h2 id="t-simular">Escribirle a Abastín (simulado)</h2>
        <p className="sec">
          Como si mandaras un WhatsApp al número de Abastín desde tu celular: el mensaje de «Conectar mi WhatsApp», «salir» o «dale 12».
          Pasa por el mismo procesamiento que el webhook firmado de Meta.
        </p>
        <form className="form-col" action={simularMensajeWhatsapp}>
          <div className="campo">
            <label htmlFor="sim-numero">Desde el número</label>
            <input id="sim-numero" name="numero" type="tel" defaultValue="+56 9 7000 0002" required />
          </div>
          <div className="campo">
            <label htmlFor="sim-texto">Mensaje</label>
            <input id="sim-texto" name="texto" type="text" defaultValue={texto ?? ""} required maxLength={500} />
          </div>
          <button className="btn" type="submit">Enviar a Abastín</button>
        </form>
      </section>
      {r.datos.length === 0 && <p className="sec">Todavía no hay mensajes.</p>}
      <ul className="lista-limpia">
        {r.datos.map((m) => (
          <li key={m.id} className="tarjeta mb">
            <p className="sec sin-margen">
              <strong>{m.canal === "teams" ? "Teams" : "WhatsApp"}</strong> · {new Date(m.creado_en).toLocaleString("es-CL", { timeZone: "America/Santiago" })}
            </p>
            <p>{m.texto}</p>
            {m.enlace.includes("/aprobar/") ? (
              <div className="acciones-fila">
              <form action={responderEnlace.bind(null, m.token, "dale", m.canal, "/dev/whatsapp")}>
                <button className="btn" type="submit">Responder «dale»</button>
              </form>
              <form action={responderEnlace.bind(null, m.token, "no", m.canal, "/dev/whatsapp")}>
                <button className="btn sec2" type="submit">Responder «no»</button>
              </form>
              </div>
            ) : m.enlace && (
              <a className="btn" href={m.enlace.replace(/^https?:\/\/[^/]+/, "")}>
                Revisar y aprobar
              </a>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
