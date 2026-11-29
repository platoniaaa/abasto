// Panel del fundador: su agenda propia para la reunión de puesta en marcha y «Próximas reuniones» (01 RF-PLAT-074.CA1 y CA8).
// TODO(definitiva): sincronizar con el calendario del fundador y mover reuniones desde aquí (la API ya lo permite).
import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { cancelarReunion, guardarAgenda } from "../acciones";

export const metadata: Metadata = { title: "Agenda de puesta en marcha" };

type Agenda = {
  duracion_minutos: number;
  margen_minutos: number;
  anticipacion_minima_horas: number;
  anticipacion_maxima_dias_corridos: number;
  cambio_hasta_horas: number;
  enlace_videollamada: string | null;
  revision: number;
  franjas: { dia_semana: number; hora_inicio: string; hora_fin: string }[];
  bloqueos: { fecha_desde: string; fecha_hasta: string; motivo: string | null }[];
};
type Reunion = { id: string; empresa_id: string; empresa: string; plan_codigo: string; persona_nombre: string; inicia_en: string; estado: string; revision: number };

const PLAN: Record<string, string> = { pago: "Premium", corporativo: "Corporativo" };
const cuando = (iso: string) =>
  new Date(iso).toLocaleString("es-CL", { timeZone: "America/Santiago", weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

export default async function AgendaPanel({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [a, rs] = await Promise.all([llamarApi<Agenda>("/api/v1/plataforma/agenda"), llamarApi<Reunion[]>("/api/v1/plataforma/reuniones")]);
  if (!a.ok) return <Aviso variante="error">{a.error.mensaje}</Aviso>;
  const c = a.datos;
  const reuniones = rs.ok ? rs.datos : [];
  return (
    <>
      <h1>Agenda de puesta en marcha</h1>
      {error && <Aviso variante="error">{error}</Aviso>}
      {ok && <Aviso variante="exito">{ok}</Aviso>}
      <section className="tarjeta mb" aria-labelledby="t-proximas">
        <h2 id="t-proximas">Próximas reuniones</h2>
        {reuniones.length === 0 ? (
          <p className="sec">No hay reuniones agendadas.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Hora</th>
                <th>Empresa</th>
                <th>Plan</th>
                <th>Persona</th>
                <th>Estado</th>
                <th>Cancelar</th>
              </tr>
            </thead>
            <tbody>
              {reuniones.map((r) => (
                <tr key={r.id}>
                  <td>{cuando(r.inicia_en)}</td>
                  <td>
                    <Link href={`/plataforma/empresas/${r.empresa_id}`}>{r.empresa}</Link>
                  </td>
                  <td>{PLAN[r.plan_codigo] ?? r.plan_codigo}</td>
                  <td>{r.persona_nombre}</td>
                  <td>{r.estado}</td>
                  <td>
                    {r.estado === "agendada" && (
                      <form action={cancelarReunion.bind(null, r.id, r.revision)} aria-label={`Cancelar la reunión de ${r.empresa}`}>
                        <input name="motivo" required maxLength={300} placeholder="Motivo" aria-label="Motivo" />
                        <button className="btn sec2 peq" type="submit">
                          Cancelar
                        </button>
                      </form>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      <form className="tarjeta form-grid" action={guardarAgenda} aria-label="Disponibilidad">
        <input type="hidden" name="revision" value={c.revision} />
        <div className="campo">
          <label htmlFor="ag-f">Franjas semanales, una por línea: día (1 = lunes … 7 = domingo) y horas de Chile, por ejemplo «1 09:00-13:00»</label>
          <textarea id="ag-f" name="franjas" rows={6} defaultValue={c.franjas.map((f) => `${f.dia_semana} ${f.hora_inicio.slice(0, 5)}-${f.hora_fin.slice(0, 5)}`).join("\n")} />
        </div>
        <div className="campo">
          <label htmlFor="ag-d">Duración (minutos)</label>
          <input id="ag-d" name="duracion_minutos" type="number" min={15} max={240} required defaultValue={c.duracion_minutos} />
          <label htmlFor="ag-m">Margen entre reuniones (minutos)</label>
          <input id="ag-m" name="margen_minutos" type="number" min={0} max={120} required defaultValue={c.margen_minutos} />
          <label htmlFor="ag-a">Anticipación mínima (horas)</label>
          <input id="ag-a" name="anticipacion_minima_horas" type="number" min={0} max={720} required defaultValue={c.anticipacion_minima_horas} />
          <label htmlFor="ag-x">Hasta cuántos días adelante</label>
          <input id="ag-x" name="anticipacion_maxima_dias_corridos" type="number" min={1} max={90} required defaultValue={c.anticipacion_maxima_dias_corridos} />
          <label htmlFor="ag-c">El cliente puede cambiarla hasta (horas antes)</label>
          <input id="ag-c" name="cambio_hasta_horas" type="number" min={0} max={168} required defaultValue={c.cambio_hasta_horas} />
          <label htmlFor="ag-v">Enlace fijo de videollamada (https://)</label>
          <input id="ag-v" name="enlace_videollamada" type="url" pattern="https://.*" maxLength={300} defaultValue={c.enlace_videollamada ?? ""} />
        </div>
        <div className="campo">
          <label htmlFor="ag-b">Días bloqueados, una por línea, por ejemplo «2026-12-24 2026-12-31 Vacaciones»</label>
          <textarea id="ag-b" name="bloqueos" rows={3} defaultValue={c.bloqueos.map((b) => `${b.fecha_desde} ${b.fecha_hasta} ${b.motivo ?? ""}`.trim()).join("\n")} />
        </div>
        <button className="btn" type="submit">
          Guardar la agenda
        </button>
      </form>
    </>
  );
}
