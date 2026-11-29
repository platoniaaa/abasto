// Panel del fundador: el canal WhatsApp de Abasto (B10). Un solo número (Abastín) para todas las empresas. Muestra si están las
// claves (sí o no, nunca su valor), el webhook, los últimos errores sin datos personales, las plantillas que él marca como
// aprobadas por Meta y cuántas personas de cada empresa tienen WhatsApp conectado. Paso a paso: docs/operacion/activar-whatsapp.md.
import type { Metadata } from "next";
import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { marcarPlantillaWhatsapp } from "../acciones";

export const metadata: Metadata = { title: "WhatsApp de Abastín" };

type Estado = {
  claves: Record<"token" | "numero_id" | "numero_publico" | "secreto_app" | "token_verificacion", boolean>;
  envio_real: boolean;
  simulado: boolean;
  numero_abastin: string | null;
  webhook_url: string;
  webhook: { ultimo_en: string | null; validos: number; rechazados: number };
  enviados: number;
  vinculos: number;
  salidas: number;
  errores: { en: string; codigo: string }[];
  plantillas: { nombre: string; categoria: string; aprobada: boolean }[];
  empresas: { empresa_id: string; nombre: string; plan_codigo: string | null; whatsapp_conectados: number }[];
};

const CLAVES: [keyof Estado["claves"], string][] = [
  ["token", "WHATSAPP_TOKEN (token permanente)"],
  ["numero_id", "WHATSAPP_NUMERO_ID (phone_number_id)"],
  ["numero_publico", "WHATSAPP_NUMERO_PUBLICO (número de Abastín)"],
  ["secreto_app", "WHATSAPP_SECRETO_APP (firma del webhook)"],
  ["token_verificacion", "WHATSAPP_TOKEN_VERIFICACION (suscripción del webhook)"],
];

const fechaHora = (iso: string) => new Date(iso).toLocaleString("es-CL", { timeZone: "America/Santiago" });
const SiNo = ({ si }: { si: boolean }) => <span className={si ? "chip verde" : "chip gris"}>{si ? "Sí" : "No"}</span>;

export default async function PanelWhatsapp({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const r = await llamarApi<Estado>("/api/v1/plataforma/whatsapp");
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const e = r.datos;
  const aprobadas = e.plantillas.filter((p) => p.aprobada).length;
  return (
    <>
      <h1>WhatsApp de Abastín</h1>
      {error && <Aviso variante="error">{error}</Aviso>}
      {ok && <Aviso variante="exito">{ok}</Aviso>}
      <p className="sec">
        Un solo número de WhatsApp Business de Abasto conversa con las personas de todas las empresas (Premium y Corporativo).
        Los clientes no necesitan cuenta de Meta. {e.simulado ? "En este ambiente WhatsApp está simulado: nada sale a Meta." : ""}
      </p>
      <section className="tarjeta mb" aria-labelledby="t-wsp-estado">
        <h2 id="t-wsp-estado">Estado del canal</h2>
        <ul className="lista-limpia">
          <li className="fila-dato">
            <span>Envío real a Meta</span>
            <SiNo si={e.envio_real} />
          </li>
          {CLAVES.map(([clave, texto]) => (
            <li className="fila-dato" key={clave}>
              <span>{texto}</span>
              <SiNo si={e.claves[clave]} />
            </li>
          ))}
          <li className="fila-dato">
            <span>Número de Abastín</span>
            <span>{e.numero_abastin ? `+${e.numero_abastin}` : "Sin configurar"}</span>
          </li>
          <li className="fila-dato">
            <span>URL del webhook (se pega en Meta)</span>
            <code>{e.webhook_url}</code>
          </li>
          <li className="fila-dato">
            <span>Webhook recibiendo</span>
            <span>
              {e.webhook.ultimo_en ? `Último mensaje válido: ${fechaHora(e.webhook.ultimo_en)}` : "Todavía no llega ninguno"} · {e.webhook.validos} válidos,{" "}
              {e.webhook.rechazados} rechazados
            </span>
          </li>
          <li className="fila-dato">
            <span>Desde que arrancó la API</span>
            <span>
              {e.enviados} enviados · {e.vinculos} números conectados · {e.salidas} «salir»
            </span>
          </li>
        </ul>
        <h3>Últimos errores</h3>
        {e.errores.length === 0 ? (
          <p className="sec">Sin errores.</p>
        ) : (
          <ul className="lista-limpia" id="wsp-errores">
            {e.errores.map((x, i) => (
              <li className="fila-dato" key={i}>
                <span>{fechaHora(x.en)}</span>
                <code>{x.codigo}</code>
              </li>
            ))}
          </ul>
        )}
        <p className="sec">Solo códigos y horas: nunca el número, el texto ni la referencia de un mensaje.</p>
      </section>
      <section className="tarjeta mb" aria-labelledby="t-wsp-plantillas">
        <h2 id="t-wsp-plantillas">
          Plantillas ({aprobadas} de {e.plantillas.length} aprobadas)
        </h2>
        <p className="sec">
          Se suben con <code>uv run python -m infra.whatsapp.registrar_plantillas --confirmar</code>. Cuando Meta apruebe cada una,
          márcala aquí.
        </p>
        <ul className="lista-limpia">
          {e.plantillas.map((p) => (
            <li className="fila-dato" key={p.nombre}>
              <span>
                <code>{p.nombre}</code> <span className="sec">{p.categoria === "AUTHENTICATION" ? "autenticación" : "utilidad"}</span>
              </span>
              <form action={marcarPlantillaWhatsapp.bind(null, p.nombre, !p.aprobada)}>
                <button className={p.aprobada ? "btn sec2 peq" : "btn peq"} type="submit" aria-label={`${p.aprobada ? "Desmarcar" : "Marcar aprobada"} ${p.nombre}`}>
                  {p.aprobada ? "Aprobada ✓ (desmarcar)" : "Marcar aprobada"}
                </button>
              </form>
            </li>
          ))}
        </ul>
      </section>
      <section className="tarjeta" aria-labelledby="t-wsp-empresas">
        <h2 id="t-wsp-empresas">Personas con WhatsApp conectado, por empresa</h2>
        <table>
          <thead>
            <tr>
              <th scope="col">Empresa</th>
              <th scope="col">Plan</th>
              <th scope="col">Con WhatsApp</th>
            </tr>
          </thead>
          <tbody>
            {e.empresas.map((x) => (
              <tr key={x.empresa_id}>
                <td>{x.nombre}</td>
                <td>{x.plan_codigo ?? "—"}</td>
                <td>{x.whatsapp_conectados}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
