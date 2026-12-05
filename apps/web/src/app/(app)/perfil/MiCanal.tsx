// «Dónde te habla Abasto» (05 RF-ABA-151): cada persona elige solo en la app (siempre disponible), correo o WhatsApp. El plan
// y el WhatsApp vinculado deciden qué se puede elegir; la API lo vuelve a comprobar.
import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { CampoCodigo } from "../../CampoCodigo";
import { guardarMiCanal } from "../abastin/acciones";
import { type MiCanal as MiCanalDatos, NOMBRE_CANAL, textoCanalDeEmpresa } from "../abastin/companero";

export const TITULO_MI_CANAL = "Dónde te habla Abasto";
export const TEXTO_GUARDADO = "Listo. Abasto te hablará por donde elegiste.";

export function FormMiCanal({ datos, accion }: { datos: MiCanalDatos; accion: (d: FormData) => void | Promise<void> }) {
  const sinWhatsapp = datos.opciones.some((o) => o.canal === "whatsapp" && !o.disponible && o.motivo === "Primero vincula tu WhatsApp.");
  return (
    <form action={accion}>
      {/* Sin elección propia rige el canal de la empresa: se dice, pero no se marca como si la persona lo hubiera elegido. */}
      {datos.elegido === null && <p className="sec">{textoCanalDeEmpresa(datos.canal)}</p>}
      <fieldset className="sin-borde">
        <legend className="oculto-visual">{TITULO_MI_CANAL}</legend>
        {datos.opciones.map((o) => (
          <label className="check" key={o.canal}>
            <input
              type="radio"
              name="canal"
              value={o.canal}
              required
              disabled={!o.disponible}
              defaultChecked={datos.elegido === o.canal}
            />{" "}
            {NOMBRE_CANAL[o.canal]}
            {o.canal === "app" && <span className="sec"> (siempre disponible)</span>}
            {!o.disponible && o.motivo && <span className="sec"> · {o.motivo}</span>}
          </label>
        ))}
      </fieldset>
      {sinWhatsapp && (
        <p className="sec">
          <Link href="/abastin#mis-canales">Vincular mi WhatsApp</Link>
        </p>
      )}
      <CampoCodigo id="codigo-mi-canal" ayuda="Solo si pasas a correo o WhatsApp: ahí te llegan enlaces para responder órdenes." />
      <button className="btn sec2" type="submit">Guardar</button>
    </form>
  );
}

export async function MiCanal({ ok, error }: { ok?: string; error?: string }) {
  const r = await llamarApi<MiCanalDatos>("/api/v1/abastin/mi_canal");
  if (!r.ok) return null;
  return (
    <section className="tarjeta mt" id="mi-canal" aria-labelledby="t-mi-canal">
      <h2 id="t-mi-canal">{TITULO_MI_CANAL}</h2>
      {ok && <Aviso variante="exito">{TEXTO_GUARDADO}</Aviso>}
      {error && <Aviso variante="error">{error}</Aviso>}
      <FormMiCanal datos={r.datos} accion={guardarMiCanal.bind(null, r.datos.revision)} />
    </section>
  );
}
