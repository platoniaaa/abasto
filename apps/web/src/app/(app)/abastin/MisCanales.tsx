// Dónde le llegan a esta persona los avisos de Abastín (B10): su WhatsApp verificado y su conversación de Teams. Cada persona
// configura los suyos; nadie de la empresa ve ni cambia el número de otra.
import { llamarApi } from "../../../lib/api";

import { type CanalPersona, FormCanales } from "./FormCanales";

export async function MisCanales() {
  const r = await llamarApi<{ canales: CanalPersona[]; simulado: boolean }>("/api/v1/abastin/mis_canales");
  if (!r.ok) return null;
  return (
    <section className="tarjeta mt" aria-labelledby="t-mis-canales">
      <h2 id="t-mis-canales">Dónde te llegan los avisos de Abastín</h2>
      <p className="sec">
        Si el dueño elige WhatsApp o Teams, los avisos salen a tu número o a tu conversación verificados. Sin verificar, quedan en
        la bandeja de la app.
      </p>
      <FormCanales canales={r.datos.canales} simulado={r.datos.simulado} />
    </section>
  );
}
