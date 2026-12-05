// Dónde le llegan a esta persona los avisos de Abasto (B10): su WhatsApp verificado y su conversación de Teams. Cada persona
// configura los suyos; nadie de la empresa ve ni cambia el número de otra.
import { llamarApi } from "../../../lib/api";

import { type CanalPersona, FormCanales } from "./FormCanales";

export type MisCanalesDatos = {
  canales: CanalPersona[];
  simulado: boolean;
  plan_con_whatsapp: boolean;
  whatsapp_disponible: boolean;
  numero_abastin: string | null;
  aprueba: boolean;
  /** El número que mandó el código del enlace, enmascarado, esperando «¿Este es tu número?» (solo en la sesión que lo pidió). */
  whatsapp_por_confirmar?: string | null;
};

export async function MisCanales() {
  const r = await llamarApi<MisCanalesDatos>("/api/v1/abastin/mis_canales");
  if (!r.ok) return null;
  return (
    <section className="tarjeta mt" id="mis-canales" aria-labelledby="t-mis-canales">
      <h2 id="t-mis-canales">Dónde te llegan los avisos de Abasto</h2>
      <p className="sec">
        Si eliges WhatsApp en <a href="/perfil#mi-canal">«Dónde te habla Abasto»</a>, los avisos salen a tu número verificado. Sin
        verificar, quedan en la bandeja de la app.{" "}
        {r.datos.whatsapp_disponible
          ? "Con «Conectar mi WhatsApp» no escribes nada: se abre WhatsApp con un mensaje listo y solo lo envías. Para desconectar, escribe «salir» a Abasto."
          : !r.datos.plan_con_whatsapp && "WhatsApp es parte de los planes Premium y Corporativo."}
      </p>
      <FormCanales canales={r.datos.canales} simulado={r.datos.simulado} conUnToque={r.datos.whatsapp_disponible} porConfirmar={r.datos.whatsapp_por_confirmar ?? null} />
    </section>
  );
}
