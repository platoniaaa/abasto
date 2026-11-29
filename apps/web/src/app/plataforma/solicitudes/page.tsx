import type { Metadata } from "next";
import { llamarApi } from "../../../lib/api";
import { ESTADO_SOLICITUD, type SolicitudPanel } from "../../../lib/plataforma";
import { Solicitud } from "../Solicitud";

export const metadata: Metadata = { title: "Solicitudes de plan" };

const ABIERTAS = ["solicitada", "llamada_agendada", "integrando"] as const;

/** 01 RF-ADM-010: la bandeja por estado; las activas y descartadas, aparte. */
export default async function Solicitudes({ searchParams }: { searchParams: Promise<{ ok?: string; error?: string; ver?: string }> }) {
  const { ok, error, ver } = await searchParams;
  const r = await llamarApi<SolicitudPanel[]>("/api/v1/plataforma/solicitudes_plan_pago");
  if (!r.ok) return <div className="aviso error" role="alert"><p>{r.error.mensaje}</p></div>;
  const cerradas = ver === "descartada" ? "descartada" : "activo";
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Solicitudes de plan Pago</h1>
          <p className="sec sin-margen">Agenda la llamada, integra la cuenta y activa Pago a mano. El cobro va por transferencia o factura.</p>
        </div>
      </div>
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      <div className="columnas-solicitudes">
        {ABIERTAS.map((estado) => {
          const lista = r.datos.filter((s) => s.estado === estado);
          return (
            <section key={estado} aria-labelledby={`t-${estado}`}>
              <h2 id={`t-${estado}`}>
                {ESTADO_SOLICITUD[estado]} <span className="contador">{lista.length}</span>
              </h2>
              {lista.length === 0 && <p className="sec">Nada aquí.</p>}
              {lista.map((s) => (
                <Solicitud key={s.id} s={s} destino="/plataforma/solicitudes" />
              ))}
            </section>
          );
        })}
      </div>
      <section className="tarjeta" aria-labelledby="t-cerradas">
        <h2 id="t-cerradas">
          <a href="?ver=activo" aria-current={cerradas === "activo" ? "page" : undefined}>
            Activas
          </a>{" "}
          ·{" "}
          <a href="?ver=descartada" aria-current={cerradas === "descartada" ? "page" : undefined}>
            Descartadas
          </a>
        </h2>
        {r.datos.filter((s) => s.estado === cerradas).length === 0 && <p className="sec">No hay solicitudes en este grupo.</p>}
        {r.datos
          .filter((s) => s.estado === cerradas)
          .map((s) => (
            <Solicitud key={s.id} s={s} destino="/plataforma/solicitudes" />
          ))}
      </section>
    </>
  );
}
