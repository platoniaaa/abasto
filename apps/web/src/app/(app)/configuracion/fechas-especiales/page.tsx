import Link from "next/link";
import { redirect } from "next/navigation";

import type { components } from "../../../../api/esquema";
import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { puedo } from "../../../../lib/rol";

type Fechas = components["schemas"]["FechasSalida"];

const RUTA = "/configuracion/fechas-especiales";
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
const FILAS_NUEVAS = 3;

function volver(error?: string, ok?: string): never {
  const q = error ? `?error=${encodeURIComponent(error)}` : ok ? `?ok=${encodeURIComponent(ok)}` : "";
  redirect(`${RUTA}${q}`);
}

async function guardar(revision: number, datos: FormData) {
  "use server";
  const nombres = datos.getAll("nombre").map((v) => String(v).trim());
  const meses = datos.getAll("mes").map(Number);
  const moviles = datos.getAll("movil").map(String);
  const fechas = nombres
    .map((nombre, i) => ({ nombre, mes: meses[i], movil: moviles[i] === "semana_santa" ? ("semana_santa" as const) : null }))
    .filter((f) => f.nombre);
  const r = await llamarApi("/api/v1/fechas-especiales", { metodo: "PUT", cuerpo: { fechas }, revision });
  if (!r.ok) volver(r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
  volver(undefined, "Guardé el calendario. Desde el próximo cálculo, los productos marcados con una fecha usan su mes nuevo.");
}

async function volverAChile(revision: number) {
  "use server";
  const r = await llamarApi("/api/v1/fechas-especiales", { metodo: "PUT", cuerpo: { fechas: null }, revision });
  if (!r.ok) volver(r.error.mensaje);
  volver(undefined, "Volví al calendario de Chile. Desde el próximo cálculo, los productos marcados con una fecha usan su mes.");
}

function SelectorMes({ id, mes, movil }: { id: string; mes: number; movil?: string | null }) {
  if (movil) {
    // Semana Santa cae en el mes de su Viernes Santo: Abasto lo calcula cada año.
    return (
      <>
        <input type="hidden" name="mes" value={mes} />
        <input type="hidden" name="movil" value={movil} />
        <span id={id}>marzo o abril, según el año (la próxima: {MESES[mes - 1]})</span>
      </>
    );
  }
  return (
    <>
      <input type="hidden" name="movil" value="" />
      <select id={id} name="mes" defaultValue={mes}>
        {MESES.map((nombre, i) => (
          <option key={nombre} value={i + 1}>{nombre}</option>
        ))}
      </select>
    </>
  );
}

/** Fechas especiales (spec 2026-11-27-temporadas): con ellas Abasto nombra los meses fuertes de cada producto y compra antes. */
export default async function FechasEspeciales({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [r, editar] = await Promise.all([llamarApi<Fechas>("/api/v1/fechas-especiales"), puedo("motor.editar")]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const { fechas, es_de_chile: deChile, revision } = r.datos;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Fechas especiales</h1>
          <p className="sec sin-margen">
            Los meses en que muchos productos se venden más, como Fiestas Patrias en septiembre. Solo cambian lo que compra Abasto en los
            productos marcados con una fecha (en Meses fuertes del detalle de su sugerencia o en la columna Temporada de la planilla de
            productos): Abasto los compra antes del mes de la fecha y, cuando pasa, vuelve a lo normal. Si cambias el mes de una fecha, esos
            productos lo siguen desde el próximo cálculo; los marcados por mes no cambian. <Link href="/configuracion">Volver a Configuración</Link>
          </p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {!editar && <Aviso variante="info">Solo un Administrador puede cambiar el calendario.</Aviso>}
      <section className="tarjeta mb" aria-labelledby="t-fechas">
        <h2 id="t-fechas">{deChile ? "Calendario de Chile" : "Tu calendario"}</h2>
        {editar ? (
          <form action={guardar.bind(null, revision)}>
            <div className="tabla-cont" role="region" aria-label="Fechas especiales" tabIndex={0}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Fecha</th>
                    <th scope="col">Mes</th>
                  </tr>
                </thead>
                <tbody>
                  {[...fechas, ...Array.from({ length: FILAS_NUEVAS }, () => ({ nombre: "", mes: 1, movil: null }))].map((f, i) => (
                    <tr key={`${i}-${f.nombre}`}>
                      <td>
                        <label className="oculto-visual" htmlFor={`nombre-${i}`}>Nombre de la fecha {i + 1}</label>
                        <input id={`nombre-${i}`} name="nombre" type="text" maxLength={60} defaultValue={f.nombre} placeholder={f.nombre ? undefined : "Nueva fecha"} />
                      </td>
                      <td>
                        <label className="oculto-visual" htmlFor={`mes-${i}`}>Mes de la fecha {i + 1}</label>
                        <SelectorMes id={`mes-${i}`} mes={f.mes} movil={f.movil} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="sec">
              Para quitar una fecha, borra su nombre (si algún producto la tiene marcada, primero quítala de ese producto). Para agregar una,
              escríbela en una fila vacía.
            </p>
            <button className="btn" type="submit">Guardar calendario</button>
          </form>
        ) : (
          <ul className="lista-limpia">
            {fechas.map((f) => (
              <li key={f.nombre} className="fila-dato"><span>{f.nombre}</span><span className="sec">{f.movil ? "marzo o abril, según el año" : MESES[f.mes - 1]}</span></li>
            ))}
          </ul>
        )}
      </section>
      {editar && !deChile && (
        <section className="tarjeta" aria-labelledby="t-chile">
          <h2 id="t-chile">Volver al calendario de Chile</h2>
          <p className="sec">Reemplaza tus cambios por las fechas de Chile que trae Abasto.</p>
          <form action={volverAChile.bind(null, revision)}>
            <button className="btn sec2" type="submit">Volver al de Chile</button>
          </form>
        </section>
      )}
    </>
  );
}
