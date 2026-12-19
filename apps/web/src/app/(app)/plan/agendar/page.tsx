import type { Metadata } from "next";
import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../../lib/api";
import { sesionActual } from "../../../../lib/auth/sesion";

export const metadata: Metadata = { title: "Agendar la puesta en marcha" };

type Reunion = {
  id: string;
  inicia_en: string;
  termina_en: string;
  persona_nombre: string;
  persona_correo: string;
  enlace_videollamada: string | null;
  revision: number;
};
type Estado = {
  habilitada: boolean;
  reunion: Reunion | null;
  pendiente_agendar: boolean;
  puede_cambiar: boolean;
  cambio_hasta_horas?: number;
  solicitud: { contacto_nombre: string; contacto_correo: string } | null;
};
type Horarios = { duracion_minutos: number; horarios: { inicia_en: string; termina_en: string }[] };

const ZONA = "America/Santiago";
const dia = (iso: string) => new Date(iso).toLocaleDateString("es-CL", { timeZone: ZONA, weekday: "long", day: "numeric", month: "long" });
const hora = (iso: string) => new Date(iso).toLocaleTimeString("es-CL", { timeZone: ZONA, hour: "2-digit", minute: "2-digit" });
const texto = (d: FormData, n: string) => String(d.get(n) ?? "").trim() || null;

function volver(r: { ok: boolean; error?: { mensaje: string; campos?: { mensaje: string }[] } }, ok: string): never {
  const error = r.error?.campos?.[0]?.mensaje ?? r.error?.mensaje ?? "Algo falló.";
  redirect(r.ok ? `/plan/agendar?ok=${encodeURIComponent(ok)}` : `/plan/agendar?error=${encodeURIComponent(error)}`);
}

async function agendar(datos: FormData) {
  "use server";
  const r = await llamarApi("/api/v1/reunion_puesta_en_marcha", {
    metodo: "POST",
    idempotencia: randomUUID(),
    cuerpo: { inicia_en: texto(datos, "inicia_en"), persona_nombre: texto(datos, "persona_nombre"), persona_correo: texto(datos, "persona_correo") },
  });
  volver(r, "Tu reunión quedó agendada. Te mandamos la invitación por correo.");
}

async function reprogramar(id: string, revision: number, datos: FormData) {
  "use server";
  const r = await llamarApi(`/api/v1/reunion_puesta_en_marcha/${id}/reprogramar`, {
    metodo: "POST",
    revision,
    idempotencia: randomUUID(),
    cuerpo: { inicia_en: texto(datos, "inicia_en") },
  });
  volver(r, "Cambiamos la hora de tu reunión. Te mandamos la invitación actualizada.");
}

async function cancelar(id: string, revision: number) {
  "use server";
  const r = await llamarApi(`/api/v1/reunion_puesta_en_marcha/${id}/cancelar`, { metodo: "POST", revision, idempotencia: randomUUID(), cuerpo: {} });
  volver(r, "Cancelamos tu reunión. Elige otro horario cuando puedas.");
}

function ListaHorarios({ horarios }: { horarios: Horarios["horarios"] }) {
  if (!horarios.length) return <p>No quedan horarios libres por ahora. Escríbenos y la coordinamos.</p>;
  const porDia = new Map<string, Horarios["horarios"]>();
  for (const h of horarios) porDia.set(dia(h.inicia_en), [...(porDia.get(dia(h.inicia_en)) ?? []), h]);
  return (
    <fieldset className="opciones-plan horarios">
      <legend>Horario (hora de Chile)</legend>
      {[...porDia].map(([d, lista]) => (
        <div key={d} className="horarios-dia">
          <p className="sin-margen">
            <strong>{d}</strong>
          </p>
          {lista.map((h) => (
            <label key={h.inicia_en}>
              <input type="radio" name="inicia_en" value={h.inicia_en} required /> {hora(h.inicia_en)}
            </label>
          ))}
        </div>
      ))}
    </fieldset>
  );
}

/** «Agenda tu reunión de puesta en marcha» (01 RF-PLAT-074.CA2, CA6 y CA7). Sin contratación Premium o Corporativo, vuelve a /plan. */
export default async function AgendarReunion({ searchParams }: { searchParams: Promise<{ ok?: string; error?: string }> }) {
  const { ok, error } = await searchParams;
  const [sesion, e] = await Promise.all([sesionActual(), llamarApi<Estado>("/api/v1/reunion_puesta_en_marcha")]);
  if (!e.ok || !e.datos.habilitada) redirect("/plan");
  const estado = e.datos;
  const reunion = estado.reunion;
  const h = !reunion || estado.puede_cambiar ? await llamarApi<Horarios>("/api/v1/reunion_puesta_en_marcha/horarios") : null;
  const horarios = h?.ok ? h.datos.horarios : [];
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Agenda tu reunión de puesta en marcha</h1>
          <p className="sec sin-margen">Una videollamada con el fundador para integrar tu sistema de ventas y stock con Abasto.</p>
        </div>
      </div>
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {reunion ? (
        <section className="tarjeta mb" aria-labelledby="t-reunion">
          <h2 id="t-reunion">Tu reunión</h2>
          <p className="reunion-confirmada">
            <strong>
              {dia(reunion.inicia_en)}, de {hora(reunion.inicia_en)} a {hora(reunion.termina_en)}
            </strong>{" "}
            (hora de Chile), con {reunion.persona_nombre}.
          </p>
          {reunion.enlace_videollamada && (
            <p>
              Enlace: <a href={reunion.enlace_videollamada} target="_blank" rel="noreferrer">{reunion.enlace_videollamada}</a>
            </p>
          )}
          {estado.puede_cambiar ? (
            <>
              <form className="form-grid" action={reprogramar.bind(null, reunion.id, reunion.revision)} aria-label="Cambiar la hora">
                <ListaHorarios horarios={horarios} />
                <button className="btn" type="submit">
                  Cambiar la hora
                </button>
              </form>
              <form action={cancelar.bind(null, reunion.id, reunion.revision)}>
                <button className="btn sec2 peq" type="submit">
                  Cancelar la reunión
                </button>
              </form>
            </>
          ) : (
            <p className="sec">Faltan menos de {estado.cambio_hasta_horas} horas: para cambiarla, escríbenos.</p>
          )}
        </section>
      ) : (
        <form className="tarjeta form-grid" action={agendar} aria-label="Agendar la reunión">
          <ListaHorarios horarios={horarios} />
          <div className="campo">
            <label htmlFor="pn">¿Quién asiste?</label>
            <input id="pn" name="persona_nombre" required minLength={2} maxLength={80} defaultValue={estado.solicitud?.contacto_nombre ?? sesion?.nombre ?? ""} />
          </div>
          <div className="campo">
            <label htmlFor="pc">Correo para la invitación</label>
            <input id="pc" name="persona_correo" type="email" aria-describedby="pc-ayuda" defaultValue={sesion?.correo ?? ""} />
            <p id="pc-ayuda" className="sec">Va al correo de un Administrador de tu empresa. Si quieres sumar a alguien más, avísanos en la reunión.</p>
          </div>
          <button className="btn" type="submit">
            Agendar la reunión
          </button>
        </form>
      )}
    </>
  );
}
