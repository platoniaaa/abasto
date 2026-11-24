import Link from "next/link";
import { redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { elegibles, type Preferencia } from "../../../../lib/avisos";

/** Guarda las casillas de los avisos: los que no se muestran no se tocan. */
async function guardar(datos: FormData) {
  "use server";
  const actual = await llamarApi<Preferencia[]>("/api/v1/preferencias_aviso");
  if (!actual.ok) redirect(`/perfil/avisos?error=${encodeURIComponent(actual.error.mensaje)}`);
  const marcadas = new Set(datos.getAll("evento").map(String));
  const cuerpo = elegibles(actual.datos).map((p) => ({ evento: p.evento, por_correo: marcadas.has(p.evento) }));
  const r = await llamarApi("/api/v1/preferencias_aviso", { metodo: "PUT", cuerpo });
  redirect(r.ok ? "/perfil/avisos?ok=1" : `/perfil/avisos?error=${encodeURIComponent(r.error.mensaje)}`);
}

export default async function PreferenciasDeAvisos({ searchParams }: { searchParams: Promise<{ ok?: string; error?: string }> }) {
  const { ok, error } = await searchParams;
  const r = await llamarApi<Preferencia[]>("/api/v1/preferencias_aviso");
  const opciones = r.ok ? elegibles(r.datos) : [];
  return (
    <>
      <h1>Preferencias de avisos</h1>
      {ok && <Aviso variante="exito">Guardamos tus preferencias.</Aviso>}
      {error && <Aviso variante="error">{error}</Aviso>}
      {!r.ok && <Aviso variante="error">{r.error.mensaje}</Aviso>}
      <p className="sec">
        Elige qué avisos te llegan también por correo. Valen para todas tus empresas. Los avisos de seguridad, plan y cuenta siempre llegan. Lo que apagas sigue en tu{" "}
        <Link href="/avisos">bandeja de avisos</Link>.
      </p>
      {opciones.length > 0 && (
        <form className="tarjeta mt" action={guardar}>
          <fieldset>
            <legend>También por correo</legend>
            {opciones.map((p) => (
              <div className="campo" key={p.evento}>
                <label>
                  <input type="checkbox" name="evento" value={p.evento} defaultChecked={p.por_correo} /> {p.nombre}
                </label>
              </div>
            ))}
          </fieldset>
          <button className="btn" type="submit">
            Guardar
          </button>
        </form>
      )}
      <p className="mt">
        <Link href="/perfil">Volver a mi perfil</Link>
      </p>
    </>
  );
}
