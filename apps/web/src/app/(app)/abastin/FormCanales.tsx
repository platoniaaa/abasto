"use client";

import { useActionState } from "react";

import { CampoCodigo } from "../../CampoCodigo";

import { ConectarWhatsapp } from "./ConectarWhatsapp";

import { conectarTeams, confirmarWhatsapp, type EstadoCanales, pedirCodigoWhatsapp, quitarCanal } from "./acciones_canales";

export type CanalPersona = { canal: "whatsapp" | "teams"; destino: string | null; verificado: boolean; pendiente: boolean };

const INICIAL: EstadoCanales = {};

function Mensaje({ estado }: { estado: EstadoCanales }) {
  if (estado.error)
    return (
      <div className="aviso error" role="alert">
        {estado.error}
      </div>
    );
  if (estado.mensaje)
    return (
      <div className="aviso exito" role="status">
        {estado.mensaje}
      </div>
    );
  return null;
}

/** WhatsApp (número y el código que llega por el mismo canal) y Teams (un código que se le escribe al bot). */
export function FormCanales({
  canales,
  simulado,
  conUnToque = false,
  porConfirmar = null,
}: {
  canales: CanalPersona[];
  simulado: boolean;
  conUnToque?: boolean;
  porConfirmar?: string | null;
}) {
  const [wa, pedirWa, enviandoWa] = useActionState(pedirCodigoWhatsapp, INICIAL);
  const [conf, confirmar, confirmando] = useActionState(confirmarWhatsapp, INICIAL);
  const [teams, conectar, conectando] = useActionState(conectarTeams, INICIAL);
  const [quitado, quitar] = useActionState(quitarCanal, INICIAL);
  const whatsapp = canales.find((c) => c.canal === "whatsapp");
  const deTeams = canales.find((c) => c.canal === "teams");
  const esperando = !conf.mensaje && (wa.esperandoCodigo || conf.esperandoCodigo || (whatsapp?.pendiente && !whatsapp.verificado));
  return (
    <div className="form-col">
      <Mensaje estado={quitado} />
      <h3>WhatsApp</h3>
      {whatsapp?.verificado ? (
        <p>
          Verificado: <strong id="whatsapp-verificado">{whatsapp.destino}</strong>
        </p>
      ) : (
        <p className="sec">Sin número verificado.</p>
      )}
      {conUnToque && (
        <>
          <ConectarWhatsapp conectado={Boolean(whatsapp?.verificado)} porConfirmar={porConfirmar} />
          <p className="sec sin-margen">O escribe tu número y te mando un código por WhatsApp:</p>
        </>
      )}
      <form className="form-col" action={pedirWa}>
        <div className="campo">
          <label htmlFor="mc-numero">Tu número de WhatsApp, con el código del país</label>
          <input id="mc-numero" name="numero" type="tel" placeholder="+56 9 1234 5678" required />
        </div>
        <CampoCodigo id="mc-codigo-wa" ayuda="Si tienes segunda clave, tu código: cambiar el canal es una acción delicada." />
        <button className="btn sec2" type="submit" disabled={enviandoWa}>
          Mandarme el código
        </button>
        <Mensaje estado={wa} />
      </form>
      {esperando && (
        <form className="form-col" action={confirmar}>
          <div className="campo">
            <label htmlFor="mc-confirmar">Código que te llegó por WhatsApp{simulado ? " (bandeja simulada)" : ""}</label>
            <input id="mc-confirmar" name="codigo_whatsapp" inputMode="numeric" pattern="[0-9]{6}" required />
          </div>
          <button className="btn" type="submit" disabled={confirmando}>
            Verificar mi número
          </button>
        </form>
      )}
      <Mensaje estado={conf} />
      <h3>Microsoft Teams</h3>
      {deTeams?.verificado ? <p>Tu conversación con el bot de Abasto está vinculada.</p> : <p className="sec">Sin conversación vinculada.</p>}
      <form className="form-col" action={conectar}>
        <CampoCodigo id="mc-codigo-teams" ayuda="Si tienes segunda clave, tu código." />
        <button className="btn sec2" type="submit" disabled={conectando}>
          Conectar Teams
        </button>
        {teams.codigoTeams && (
          <p role="status">
            Escríbele este código al bot de Abasto en un chat personal de Teams (no en un grupo ni en un canal):{" "}
            <code id="codigo-teams">{teams.codigoTeams}</code>. Vence en 10 minutos.
          </p>
        )}
        <Mensaje estado={teams} />
      </form>
      {(whatsapp || deTeams) && (
        <form className="form-col" action={quitar}>
          <div className="campo">
            <label htmlFor="mc-quitar">Dejar de recibir avisos por</label>
            <select id="mc-quitar" name="canal" defaultValue={whatsapp ? "whatsapp" : "teams"}>
              {whatsapp && <option value="whatsapp">WhatsApp</option>}
              {deTeams && <option value="teams">Teams</option>}
            </select>
          </div>
          <CampoCodigo id="mc-codigo-quitar" ayuda="Si tienes segunda clave, tu código." />
          <button className="btn sec2" type="submit">
            Quitar
          </button>
        </form>
      )}
    </div>
  );
}
