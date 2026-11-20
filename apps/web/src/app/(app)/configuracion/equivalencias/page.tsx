import { randomUUID } from "node:crypto";

import Link from "next/link";
import { redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { puedo } from "../../../../lib/rol";

type Equivalencia = {
  id: string;
  revision: number;
  antiguo_codigo: string;
  antiguo: string | null;
  nuevo_codigo: string;
  nuevo: string | null;
  factor: number;
  es_intercambiable: boolean;
  en_ciclo: boolean;
  banderas: string[];
  actualizado_por: string | null;
};

const RUTA = "/configuracion/equivalencias";

function volver(error?: string, ok?: string): never {
  const q = error ? `?error=${encodeURIComponent(error)}` : ok ? `?ok=${encodeURIComponent(ok)}` : "";
  redirect(`${RUTA}${q}`);
}

async function crear(datos: FormData) {
  "use server";
  const cuerpo = {
    producto_antiguo_codigo: String(datos.get("antiguo") ?? "").trim(),
    producto_nuevo_codigo: String(datos.get("nuevo") ?? "").trim(),
    factor: String(datos.get("factor") ?? "1").trim() || "1", // la API lo lee a la chilena
    es_intercambiable: datos.get("intercambiable") === "si",
  };
  const r = await llamarApi("/api/v1/equivalencias", { metodo: "POST", cuerpo, idempotencia: randomUUID() });
  if (!r.ok) volver(r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
  volver(undefined, `Guardé que ${cuerpo.producto_nuevo_codigo} reemplaza a ${cuerpo.producto_antiguo_codigo}.`);
}

async function borrar(id: string, revision: number) {
  "use server";
  const r = await llamarApi(`/api/v1/equivalencias/${id}/borrar`, { metodo: "POST", revision });
  if (!r.ok) volver(r.error.mensaje);
  volver(undefined, "Borré la equivalencia.");
}

/** Códigos que reemplazan a otros (02 RF-DAT-012): la historia, el stock y el tránsito del antiguo pasan al nuevo (03 RF-MOT-031). */
export default async function Equivalencias({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [r, editar] = await Promise.all([llamarApi<{ datos: Equivalencia[]; en_ciclo: number }>("/api/v1/equivalencias"), puedo("equivalencias.editar")]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Equivalencias de productos</h1>
          <p className="sec sin-margen">
            Cuando un código reemplaza a otro, Abasto suma la historia, el stock y lo que viene en camino del antiguo al nuevo, multiplicados por el factor (unidades del nuevo por cada unidad del antiguo), y deja de sugerir el antiguo.{" "}
            <Link href="/configuracion">Volver a Configuración</Link>
          </p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {r.datos.en_ciclo > 0 && (
        <Aviso variante="atencion" titulo="REEMPLAZO_CICLO">
          {r.datos.en_ciclo === 1 ? "1 equivalencia forma" : `${r.datos.en_ciclo} equivalencias forman`} un ciclo: el cálculo no las aplica hasta que borres una de las relaciones marcadas.
        </Aviso>
      )}
      {!editar && <Aviso variante="info">Solo un Administrador puede crear o borrar equivalencias.</Aviso>}
      <section className="tarjeta mb" aria-labelledby="t-eq">
        <h2 id="t-eq">Equivalencias vigentes</h2>
        {r.datos.datos.length === 0 ? (
          <p className="sec">Todavía no hay equivalencias.</p>
        ) : (
          <div className="tabla-cont" role="region" aria-label="Equivalencias de productos" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th scope="col">Código antiguo</th>
                  <th scope="col">Lo reemplaza</th>
                  <th scope="col" className="num">Factor</th>
                  <th scope="col">Estado</th>
                  {editar && <th scope="col"><span className="oculto-visual">Acciones</span></th>}
                </tr>
              </thead>
              <tbody>
                {r.datos.datos.map((e) => (
                  <tr key={e.id}>
                    <td><span className="cod">{e.antiguo_codigo}</span> {e.antiguo}</td>
                    <td><span className="cod">{e.nuevo_codigo}</span> {e.nuevo}</td>
                    <td className="num">{e.factor.toLocaleString("es-CL")}</td>
                    <td>
                      {e.en_ciclo ? (
                        <span className="chip rojo" title="Los reemplazos de este código forman un ciclo.">REEMPLAZO_CICLO · en ciclo</span>
                      ) : (
                        <span className="chip verde">Se aplica</span>
                      )}
                    </td>
                    {editar && (
                      <td>
                        <form action={borrar.bind(null, e.id, e.revision)}>
                          <button className="btn sec2 peq" type="submit" aria-label={`Borrar la equivalencia de ${e.antiguo_codigo}`}>Borrar</button>
                        </form>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {editar && (
        <section className="tarjeta" aria-labelledby="t-nueva-eq">
          <h2 id="t-nueva-eq">Nueva equivalencia</h2>
          <form action={crear}>
            <div className="form-grid">
              <div className="campo"><label htmlFor="antiguo">Código antiguo</label><input id="antiguo" name="antiguo" type="text" required maxLength={80} /></div>
              <div className="campo"><label htmlFor="nuevo">Código que lo reemplaza</label><input id="nuevo" name="nuevo" type="text" required maxLength={80} /></div>
              <div className="campo"><label htmlFor="factor">Factor</label><input id="factor" name="factor" type="text" inputMode="decimal" defaultValue="1" /></div>
            </div>
            <label className="check mt">
              <input type="checkbox" name="intercambiable" value="si" /> Son intercambiables (el cliente acepta cualquiera)
            </label>
            <button className="btn mt" type="submit">Guardar equivalencia</button>
          </form>
        </section>
      )}
    </>
  );
}
