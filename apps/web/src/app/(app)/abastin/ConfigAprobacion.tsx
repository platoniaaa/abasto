// Cómo aprueba el dueño las propuestas de Abastin (05 §3.15.2): canal, quién aprueba, monto máximo, días y hora de revisión.
// La API vuelve a validar todo; las personas que se pueden elegir son las que tienen permiso de aprobar.
import Link from "next/link";

import { llamarApi } from "../../../lib/api";

import { CampoCodigo } from "../../CampoCodigo";
import { guardarAprobacion } from "./acciones";

export type ConfigAprobacion = {
  canal: "app" | "correo" | "whatsapp" | "teams";
  /** Los que el plan deja elegir: Gratis, prueba y «1 sucursal» solo la app; Premium y Corporativo, todos. */
  canales_permitidos: string[];
  aprobadores: string[] | null;
  monto_maximo_clp: number | null;
  dias: number[];
  hora: number | null;
  personas: { id: string; nombre: string }[];
  whatsapp_simulado: boolean;
  /** La del `If-Match` del PUT: si otra persona guardó antes, la API responde 412 y no pisa su cambio. */
  revision: number;
};

const DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];
const CANALES: { valor: ConfigAprobacion["canal"]; texto: string }[] = [
  { valor: "app", texto: "Solo en la app (bandeja «Abastin propone»)" },
  { valor: "correo", texto: "Correo con enlace para responder «dale»" },
  { valor: "whatsapp", texto: "WhatsApp: respondes «dale» o «no»" },
  { valor: "teams", texto: "Teams: respondes «dale» o «no»" },
];

export async function ConfigAprobacionAbastin() {
  const r = await llamarApi<ConfigAprobacion>("/api/v1/abastin/aprobacion");
  if (!r.ok) return null;
  const c = r.datos;
  return (
    <form className="tarjeta mt" action={guardarAprobacion} aria-labelledby="t-aprobacion">
      <input type="hidden" name="revision" value={c.revision} />
      <h2 id="t-aprobacion">Cómo apruebas lo que propone Abastin</h2>
      <p className="sec">Nada se envía al proveedor sin tu «dale». Elige por dónde te aviso y quién puede aprobar.</p>
      <fieldset className="campo">
        <legend>Canal de aprobación</legend>
        {CANALES.filter((x) => c.canales_permitidos.includes(x.valor)).map((x) => (
          <label key={x.valor} className="opcion">
            <input type="radio" name="canal" value={x.valor} defaultChecked={c.canal === x.valor} /> {x.texto}
          </label>
        ))}
        {c.canales_permitidos.length === 1 && (
          <p className="sec">
            Tu plan aprueba en la app. Correo, WhatsApp y Teams vienen con Premium y Corporativo: <Link href="/plan">ver planes</Link>.
          </p>
        )}
        {c.whatsapp_simulado && c.canales_permitidos.length > 1 && (
          <p className="sec">
            <strong>Solo ambiente local:</strong> WhatsApp y Teams están simulados. Mira los mensajes en <Link href="/dev/whatsapp">la bandeja simulada</Link>.
          </p>
        )}
      </fieldset>
      <fieldset className="campo">
        <legend>Quién aprueba</legend>
        <label className="opcion">
          <input type="checkbox" name="todos" value="1" defaultChecked={c.aprobadores === null} /> Todas las personas con permiso para aprobar
        </label>
        {c.personas.map((p) => (
          <label key={p.id} className="opcion">
            <input type="checkbox" name="aprobadores" value={p.id} defaultChecked={c.aprobadores?.includes(p.id) ?? false} /> {p.nombre}
          </label>
        ))}
      </fieldset>
      <div className="campo">
        <label htmlFor="monto-maximo">Monto máximo por pedido que Abastin puede proponer (CLP)</label>
        <input id="monto-maximo" name="monto_maximo_clp" type="number" min={1} step={1} placeholder="Sin tope" defaultValue={c.monto_maximo_clp ?? ""} />
      </div>
      <fieldset className="campo">
        <legend>Días de revisión</legend>
        {DIAS.map((d, i) => (
          <label key={d} className="opcion">
            <input type="checkbox" name="dias" value={String(i + 1)} defaultChecked={c.dias.includes(i + 1)} /> {d}
          </label>
        ))}
      </fieldset>
      <div className="campo">
        <label htmlFor="hora-revision">Hora de la revisión</label>
        <select id="hora-revision" name="hora" defaultValue={c.hora === null ? "" : String(c.hora)}>
          <option value="">Sin revisión automática</option>
          {Array.from({ length: 24 }, (_, h) => (
            <option key={h} value={String(h)}>
              {String(h).padStart(2, "0")}:00
            </option>
          ))}
        </select>
      </div>
      <CampoCodigo id="codigo-aprobacion" ayuda="Solo si cambias el canal o el monto máximo: es una acción delicada (si no tienes segunda clave, basta tu sesión reciente)." />
      <button className="btn sec2" type="submit">Guardar</button>
      <p className="sec sin-margen">
        Los correos de pedidos de tus proveedores están en <Link href="/proveedores">Proveedores</Link>.
      </p>
    </form>
  );
}
