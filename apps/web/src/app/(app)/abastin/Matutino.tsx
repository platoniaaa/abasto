// El mensaje matutino de Abastín en la app (decisión del fundador del 18-11-2026): lo que conviene pedir hoy, con el porqué en
// números del motor. Por correo, WhatsApp o Teams llega el mismo texto a la hora de revisión, si el plan lo permite.
import "./mensajes.css";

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
    <section className="tarjeta mb mensaje-abastin" aria-labelledby="t-matutino">
      <h2 id="t-matutino">Tu mensaje de Abastín de hoy</h2>
      <p className="mensaje-abastin__texto">{m.texto}</p>
      {m.destacados.length > 0 && (
        <ul className="lista-limpia mensaje-abastin__lista">
          {m.destacados.map((d) => (
            <li className="mensaje-abastin__item" key={`${d.codigo}-${d.proveedor}`}>
              <p className="mensaje-abastin__producto">
                <strong>{d.descripcion}</strong> <span className="cod">{d.codigo}</span>
              </p>
              <p className="mensaje-abastin__detalle">
                Pide {num(d.cantidad, 0)} u a {d.proveedor}.
                {d.dias_para_agotar !== null && ` Te alcanza para ${num(d.dias_para_agotar, 1)} días.`}
                {d.riesgo_de_quiebre && " Está por quebrarse."}
              </p>
              {d.porque && <p className="mensaje-abastin__detalle sec">{d.porque}</p>}
            </li>
          ))}
        </ul>
      )}
      <p className="sec mensaje-abastin__texto">
        {m.hora === null ? "Sin revisión automática." : `Abastín revisa a las ${String(m.hora).padStart(2, "0")}:00 y te avisa por ${CANAL[m.canal]}.`}
      </p>
      <Link className="btn" href="/abastin">Revisar y aprobar</Link>
    </section>
  );
}
