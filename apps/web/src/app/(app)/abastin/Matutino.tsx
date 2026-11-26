// El mensaje matutino de Abastín en la app (decisión del fundador del 18-11-2026): lo que conviene pedir hoy, con el porqué en
// números del motor. Por correo, WhatsApp o Teams llega el mismo texto a la hora de revisión, si el plan lo permite.
import Link from "next/link";

import { llamarApi } from "../../../lib/api";
import { num } from "../../../lib/flujo";

export type Matutino = {
  ordenes: number;
  total_clp: number;
  proveedores: string[];
  destacados: {
    codigo: string;
    descripcion: string;
    cantidad: number;
    proveedor: string;
    dias_para_agotar: number | null;
    riesgo_de_quiebre: boolean;
    porque: string | null;
  }[];
  texto: string;
  /** Los lunes, la línea de lo que habrías ahorrado (ya va en `texto`), si la prueba con el pasado está en caché. */
  ahorro?: string | null;
  canal: "app" | "correo" | "whatsapp" | "teams";
  hora: number | null;
  revisado_en: string | null;
};

const CANAL: Record<Matutino["canal"], string> = { app: "la app", correo: "correo", whatsapp: "WhatsApp", teams: "Teams" };

export async function MensajeMatutino() {
  const r = await llamarApi<Matutino>("/api/v1/abastin/matutino");
  if (!r.ok || r.datos.ordenes === 0) return null;
  const m = r.datos;
  return (
    <section className="tarjeta mb" aria-labelledby="t-matutino">
      <h2 id="t-matutino">Tu mensaje de Abastín de hoy</h2>
      <p>{m.texto}</p>
      {m.destacados.length > 0 && (
        <ul className="lista-limpia">
          {m.destacados.map((d) => (
            <li className="fila-dato" key={`${d.codigo}-${d.proveedor}`}>
              <div>
                <strong>{d.codigo}</strong> {d.descripcion} · {num(d.cantidad, 0)} u a {d.proveedor}
                <div className="sec">
                  {d.dias_para_agotar !== null && `Quedan para ${num(d.dias_para_agotar, 1)} días`}
                  {d.riesgo_de_quiebre && " · riesgo de quiebre"}
                  {d.porque && ` · ${d.porque}`}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
      <p className="sec">
        {m.hora === null ? "Sin revisión automática." : `Abastín revisa a las ${String(m.hora).padStart(2, "0")}:00 y te avisa por ${CANAL[m.canal]}.`}
      </p>
      <Link className="btn" href="/abastin">Revisar y aprobar</Link>
    </section>
  );
}
