// Solo ambiente local: los avisos push que el trabajador «mandó» a esta persona (proto/pwa). No pasan por ningún servicio externo:
// el trabajador los escribe en .push/ y esta página los lista. «Mostrar en el teléfono» le pide al service worker la misma
// notificación que mostraría un push real, para ver cómo se ve y adónde lleva al tocarla.
// TODO(definitiva): sale cuando el envío real (Web Push con VAPID) esté probado en los tres servicios de push.
import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { MostrarNotificacion } from "./MostrarNotificacion";

export const metadata: Metadata = { title: "Prueba de avisos" };

type Push = { id: string; creado_en: string; titulo: string; cuerpo: string; url: string };

export default async function BandejaPush() {
  if (process.env.ABASTO_AMBIENTE !== "local") notFound();
  const r = await llamarApi<Push[]>("/api/v1/dev/push");
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  return (
    <>
      <h1>Push simulados</h1>
      <p className="sec">
        <strong>Solo ambiente local.</strong> Aquí ves las notificaciones que Abasto te mandaría al teléfono.
      </p>
      {r.datos.length === 0 && <p className="sec">Todavía no hay notificaciones. Actívalas en tu perfil y manda una orden a aprobación.</p>}
      <ul className="lista-limpia" data-prueba="push-simulados">
        {r.datos.map((p) => (
          <li key={p.id} className="tarjeta mb">
            <p className="sec sin-margen">{new Date(p.creado_en).toLocaleString("es-CL", { timeZone: "America/Santiago" })}</p>
            <p>
              <strong>{p.titulo}</strong>
              <br />
              {p.cuerpo}
            </p>
            <div className="acciones-fila">
              <a className="btn" href={p.url}>
                Abrir
              </a>
              <MostrarNotificacion titulo={p.titulo} cuerpo={p.cuerpo} url={p.url} etiqueta={`dev-${p.id}`} />
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}
