// Panel del fundador: las tareas automáticas (docs/superpowers/specs/2026-11-27-robustez.md §2.5). Solo nombres de tareas,
// motivos, fechas y conteos: ningún dato comercial. Se lee en vivo de la cola, así que muestra también un trabajador detenido.
import type { Metadata } from "next";
import type { components } from "../../../api/esquema";
import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { fechaHora, hace } from "../../../lib/plataforma";

export const metadata: Metadata = { title: "Tareas automáticas" };

type EstadoTareas = components["schemas"]["EstadoTareas"];
type Tarea = components["schemas"]["TareaEnPanel"];

const cada = (minutos: number) => (minutos % 60 === 0 ? (minutos === 60 ? "cada hora" : `cada ${minutos / 60} h`) : `cada ${minutos} min`);

function Estado({ tarea, detenida }: { tarea: Tarea; detenida: boolean }) {
  if (detenida) return <span className="chip rojo">Detenida</span>;
  if (tarea.en_curso_desde) return <span className="chip neutro">Corriendo</span>;
  if (!tarea.ultimo_exito_en) return <span className="chip gris">Sin correr aún</span>;
  return <span className="chip verde">Al día</span>;
}

export default async function TareasPanel() {
  const r = await llamarApi<EstadoTareas>("/api/v1/plataforma/tareas");
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const { trabajador, tareas, alerta, anteriores } = r.datos;
  const detenidas = new Set((alerta?.detenidas ?? []).map((d) => d.tarea));
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Tareas automáticas</h1>
          <p className="sec sin-margen">Sincronizaciones, revisiones de Abastín y correos programados. Se revisan solas cada 5 minutos.</p>
        </div>
      </div>
      {trabajador.activo ? (
        <Aviso variante="exito">Trabajador activo · latido {hace(trabajador.latido_en)}.</Aviso>
      ) : (
        <Aviso variante="error" titulo="El trabajador no está corriendo">
          Las tareas automáticas están detenidas{trabajador.latido_en ? ` desde ${fechaHora(trabajador.latido_en)}` : ""}. Revisa el
          servicio de la API en Render y su registro.
        </Aviso>
      )}
      {alerta && (
        <section className="tarjeta mb" aria-labelledby="t-detenidas">
          <h2 id="t-detenidas">
            {alerta.detenidas.length === 1 ? "Una tarea detenida" : `${alerta.detenidas.length} tareas detenidas`}
          </h2>
          <p className="sec">
            Alerta abierta el {fechaHora(alerta.abierta_en)} · {alerta.ocurrencias === 1 ? "1 vez" : `${alerta.ocurrencias} veces`} · última
            revisión {fechaHora(alerta.revisada_en ?? alerta.ultima_ocurrencia_en)}. Se cierra sola cuando vuelven a correr.
          </p>
          <ul className="lista-limpia">
            {alerta.detenidas.map((d) => (
              <li className="fila-dato" key={`${d.tarea}-${d.motivo}`}>
                <span>
                  <strong>{d.texto}</strong> · {d.motivo_texto}
                </span>
                <span className="sec">desde {fechaHora(d.desde ?? null)} ({d.minutos.toLocaleString("es-CL")} min)</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <div className="tabla-cont mb" role="region" aria-label="Tareas automáticas" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Tarea</th>
              <th scope="col">Frecuencia</th>
              <th scope="col">Estado</th>
              <th scope="col">Último éxito</th>
              <th scope="col">Última falla</th>
              <th scope="col">En curso o en cola</th>
            </tr>
          </thead>
          <tbody>
            {tareas.map((t) => (
              <tr key={t.nombre}>
                <td>
                  {t.texto}
                  <div className="sec">{t.nombre}</div>
                </td>
                <td>{cada(t.cada_minutos)}</td>
                <td>
                  <Estado tarea={t} detenida={detenidas.has(t.nombre)} />
                </td>
                <td>{t.ultimo_exito_en ? hace(t.ultimo_exito_en) : "Nunca"}</td>
                <td>{t.ultima_falla_en ? hace(t.ultima_falla_en) : "—"}</td>
                <td>
                  {t.en_curso_desde ? `corriendo desde ${fechaHora(t.en_curso_desde)}` : t.en_cola_desde ? `en cola desde ${fechaHora(t.en_cola_desde)}` : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <section className="tarjeta" aria-labelledby="t-anteriores">
        <h2 id="t-anteriores">Alertas anteriores</h2>
        {anteriores.length === 0 ? (
          <p className="sec">No hubo tareas detenidas.</p>
        ) : (
          <ul className="lista-limpia">
            {anteriores.map((a) => (
              <li className="fila-dato" key={a.abierta_en}>
                <span>{a.tareas.join(", ") || "Tareas automáticas"}</span>
                <span className="sec">
                  {fechaHora(a.abierta_en)} → {fechaHora(a.atendida_en ?? null)} · {a.nota ?? "Atendida"}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
