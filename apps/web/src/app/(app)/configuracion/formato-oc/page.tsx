import Link from "next/link";

import type { components } from "../../../../api/esquema";
import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { puedo } from "../../../../lib/rol";
import { TEXTOS_INFO, enviarFormato, guardarDelFormulario } from "./acciones";
import { type Clave, DATO_DE_COLUMNA, type Formato, OBLIGATORIAS, vistaPrevia } from "./formato";

type Salida = components["schemas"]["FormatoSalida"];

async function guardar(revision: number, actual: Formato, plantillas: Salida["plantillas"], datos: FormData) {
  "use server";
  await guardarDelFormulario(revision, actual, plantillas, datos);
}

async function volverAChile(revision: number) {
  "use server";
  await enviarFormato(revision, null, "Volviste a la plantilla de Chile. Se usará en todas las descargas.");
}

/** Las 18 columnas: primero las que salen, en su orden; después las que no salen, en el orden de la plantilla de Chile. */
function filas(formato: Formato, chile: Formato): { clave: Clave; nombre: string; incluida: boolean }[] {
  const incluidas = formato.columnas.map((c) => ({ clave: c.clave, nombre: c.nombre, incluida: true }));
  const usadas = new Set(incluidas.map((c) => c.clave));
  const resto = chile.columnas.filter((c) => !usadas.has(c.clave)).map((c) => ({ clave: c.clave, nombre: c.nombre, incluida: false }));
  return [...incluidas, ...resto];
}

/** Formato de órdenes para tu sistema (bloque 5): cómo salen las OC que se descargan en CSV y Excel. */
export default async function FormatoOrdenes({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string; info?: string }> }) {
  const { error, ok, info } = await searchParams;
  // `info` es un código conocido (nunca un texto que venga en la dirección).
  const textoInfo = info !== undefined && Object.hasOwn(TEXTOS_INFO, info) ? TEXTOS_INFO[info as keyof typeof TEXTOS_INFO] : null;
  if (!(await puedo("empresa.editar"))) return <Aviso variante="info">Solo un Administrador puede cambiar el formato de las órdenes.</Aviso>;
  const r = await llamarApi<Salida>("/api/v1/empresa/formato-oc");
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const { formato, es_por_defecto: porDefecto, plantillas, revision } = r.datos;
  const lista = filas(formato, plantillas.chile);
  const ultimaIncluida = formato.columnas.length - 1;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Formato de órdenes para tu sistema</h1>
          <p className="sec sin-margen">
            Cómo salen las columnas, fechas y decimales cuando descargas tus órdenes de compra en CSV o Excel para cargarlas en tu sistema
            de compras o contabilidad. El JSON siempre sale igual. <Link href="/configuracion">Volver a Configuración</Link>
          </p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {textoInfo && <div className="aviso info" role="status"><p>{textoInfo}</p></div>}
      <form action={guardar.bind(null, revision, formato, plantillas)}>
        <section className="tarjeta mb" aria-labelledby="t-plantilla">
          <h2 id="t-plantilla">Plantilla</h2>
          <div className="campo">
            <label htmlFor="plantilla">Plantilla</label>
            <select id="plantilla" name="plantilla" defaultValue={formato.plantilla}>
              <option value="chile">Chile (recomendada)</option>
              <option value="generica">Genérica</option>
            </select>
            <p className="campo__ayuda">
              Chile: punto y coma, fechas dd-mm-aaaa y coma decimal, como abre Excel en Chile. Genérica: coma, fechas aaaa-mm-dd y punto
              decimal. Si cambias la plantilla y guardas, las columnas, fechas y decimales vuelven a los de esa plantilla.
            </p>
          </div>
        </section>
        <section className="tarjeta mb" aria-labelledby="t-columnas">
          <h2 id="t-columnas">Columnas</h2>
          <div className="tabla-cont" role="region" aria-label="Columnas del archivo" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th scope="col">Incluir</th>
                  <th scope="col">Nombre en el archivo</th>
                  <th scope="col">Qué dato lleva</th>
                  <th scope="col">Orden</th>
                </tr>
              </thead>
              <tbody>
                {lista.map((c, i) => (
                  <tr key={c.clave}>
                    <td>
                      <input type="hidden" name="orden" value={c.clave} />
                      {OBLIGATORIAS.has(c.clave) ? (
                        <span>Siempre va</span>
                      ) : (
                        <>
                          <label className="oculto-visual" htmlFor={`incluir-${c.clave}`}>Incluir {c.nombre}</label>
                          <input id={`incluir-${c.clave}`} type="checkbox" name="incluir" value={c.clave} defaultChecked={c.incluida} />
                        </>
                      )}
                    </td>
                    <td>
                      <label className="oculto-visual" htmlFor={`nombre-${c.clave}`}>Nombre de la columna {i + 1}</label>
                      <input id={`nombre-${c.clave}`} name={`nombre_${c.clave}`} type="text" maxLength={40} required defaultValue={c.nombre} />
                    </td>
                    <td className="sec">{DATO_DE_COLUMNA[c.clave]}</td>
                    <td>
                      {/* Solo se ordenan las columnas que salen: las demás van al final y se mueven después de incluirlas. */}
                      <button className="btn fantasma" type="submit" name="mover" value={`${c.clave}:arriba`} disabled={!c.incluida || i === 0} aria-label={`Subir ${c.nombre}`}>
                        Subir
                      </button>{" "}
                      <button className="btn fantasma" type="submit" name="mover" value={`${c.clave}:abajo`} disabled={!c.incluida || i >= ultimaIncluida} aria-label={`Bajar ${c.nombre}`}>
                        Bajar
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="sec">
            «Subir» y «Bajar» guardan el formato con la columna en su nuevo lugar. Para ordenar una columna que no sale, márcala en
            «Incluir» y guarda primero. La columna Aviso siempre va: dice qué dato le falta a una línea, para que nada se pierda sin
            avisar. Puedes cambiarle el nombre y moverla.
          </p>
        </section>
        <section className="tarjeta mb" aria-labelledby="t-detalles">
          <h2 id="t-detalles">Separadores y fechas</h2>
          <div className="campo">
            <label htmlFor="separador">Separador de columnas</label>
            <select id="separador" name="separador" defaultValue={formato.separador}>
              <option value=";">Punto y coma (;)</option>
              <option value=",">Coma (,)</option>
            </select>
          </div>
          <div className="campo">
            <label htmlFor="formato_fecha">Formato de fecha</label>
            <select id="formato_fecha" name="formato_fecha" defaultValue={formato.formato_fecha}>
              <option value="dd-mm-aaaa">dd-mm-aaaa</option>
              <option value="aaaa-mm-dd">aaaa-mm-dd</option>
            </select>
          </div>
          <div className="campo">
            <label htmlFor="separador_decimal">Decimales</label>
            <select id="separador_decimal" name="separador_decimal" defaultValue={formato.separador_decimal}>
              <option value=",">Coma (1,5)</option>
              <option value=".">Punto (1.5)</option>
            </select>
            <p className="campo__ayuda">Si separas las columnas con coma, los decimales deben ir con punto.</p>
          </div>
          <div className="campo">
            <label>
              <input type="checkbox" name="encabezado" value="si" defaultChecked={formato.encabezado} /> Incluir fila de encabezado
            </label>
          </div>
          <button className="btn" type="submit">Guardar</button>
        </section>
      </form>
      <section className="tarjeta mb" aria-labelledby="t-vista">
        <h2 id="t-vista">Vista previa</h2>
        <p className="sec">Así se ve hoy tu archivo CSV con una línea de ejemplo (datos inventados). Guarda para ver tus cambios.</p>
        <div className="tabla-cont" role="region" aria-label="Vista previa del archivo" tabIndex={0}>
          <pre className="vista-previa">{vistaPrevia(formato).join("\n")}</pre>
        </div>
      </section>
      {!porDefecto && (
        <section className="tarjeta" aria-labelledby="t-chile">
          <h2 id="t-chile">Volver a la plantilla de Chile</h2>
          <p className="sec">Reemplaza tus cambios por las columnas, fechas y decimales de la plantilla de Chile.</p>
          <form action={volverAChile.bind(null, revision)}>
            <button className="btn sec2" type="submit">Volver a la plantilla de Chile</button>
          </form>
        </section>
      )}
    </>
  );
}
