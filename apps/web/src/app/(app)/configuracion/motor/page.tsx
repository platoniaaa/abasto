import { randomUUID } from "node:crypto";

import Link from "next/link";
import { redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { puedo } from "../../../../lib/rol";

type Valor = number | string;
type Parametro = { clave: string; grupo: string; nombre: string; unidad: string; valor: Valor; defecto: Valor; minimo: number | null; maximo: number | null; entero: boolean; opciones: string[] };
type Cambio = { clave: string; nombre: string; antes: Valor | null; despues: Valor | null };
type Version = { version: number; motivo: string; creado_por: string | null; creado_en: string; cambios: Cambio[] };
type Configuracion = { version_vigente: number | null; tiene_corrida: boolean; parametros: Parametro[]; versiones: Version[] };
type Resumen = { monto_sugerido_clp: number; s_por_v_clp: number; quiebres_esperados_anio: number };
type Mayor = { codigo: string; sucursal: string; modo_antes: string; modo_despues: string; sugerido_antes: number; sugerido_despues: number; monto_antes_clp: number; monto_despues_clp: number };
type VistaPrevia = {
  version_vigente: number;
  cambios: Cambio[];
  huella: string;
  huella_datos: string;
  con_datos: boolean;
  antes: Resumen | null;
  despues: Resumen | null;
  productos: number;
  cambian_modo: number;
  mayores_cambios: Mayor[];
};
type Prueba = { parametros: Record<string, string>; desde_version?: number };

const RUTA = "/configuracion/motor";

const pesos = (n: number) => `$${Math.round(n).toLocaleString("es-CL")}`;
const numero = (n: number, d = 1) => n.toLocaleString("es-CL", { maximumFractionDigits: d });
const valorTexto = (v: Valor | null) => (v === null ? "—" : typeof v === "number" ? numero(v, 3) : v);
const fecha = (iso: string) => new Date(iso).toLocaleString("es-CL", { timeZone: "America/Santiago", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });

function codificar(p: Prueba): string {
  return Buffer.from(JSON.stringify(p)).toString("base64url");
}

function decodificar(texto: string | undefined): Prueba | null {
  if (!texto) return null;
  try {
    const p = JSON.parse(Buffer.from(texto, "base64url").toString("utf8")) as Prueba;
    return typeof p === "object" && p !== null && typeof p.parametros === "object" ? p : null;
  } catch {
    return null;
  }
}

function volver(q: Record<string, string>): never {
  const s = new URLSearchParams(q).toString();
  redirect(s ? `${RUTA}?${s}` : RUTA);
}

async function probar(actuales: Record<string, string>, datos: FormData) {
  "use server";
  const parametros: Record<string, string> = {};
  for (const [clave, actual] of Object.entries(actuales)) {
    const valor = String(datos.get(clave) ?? "").trim();
    if (valor !== "" && valor !== actual) parametros[clave] = valor;
  }
  volver({ probar: codificar({ parametros }) });
}

async function probarVersion(version: number) {
  "use server";
  volver({ probar: codificar({ parametros: {}, desde_version: version }) });
}

async function confirmar(prueba: string, huella: string, huellaDatos: string, datos: FormData) {
  "use server";
  const p = decodificar(prueba);
  if (!p) volver({ error: "La prueba no es válida: vuelve a probar los cambios." });
  const r = await llamarApi<{ version: number }>("/api/v1/motor/configuracion/versiones", {
    metodo: "POST",
    cuerpo: {
      parametros: p.parametros,
      desde_version: p.desde_version ?? null,
      motivo: String(datos.get("motivo") ?? "").trim(),
      huella,
      huella_datos: huellaDatos,
      confirmar_con_datos_nuevos: datos.get("datos_nuevos") === "si",
    },
    idempotencia: randomUUID(),
  });
  if (!r.ok) {
    volver({ probar: prueba, error: r.error.campos?.[0]?.mensaje ?? r.error.mensaje, ...(r.error.codigo === "CONFIRMACION_REQUERIDA" ? { datos_nuevos: "1" } : {}) });
  }
  volver({ ok: `Guardé la versión ${r.datos.version} de la configuración. Calcula de nuevo para usarla.` });
}

function ResultadoPrueba({ previa, prueba, datosNuevos }: { previa: VistaPrevia; prueba: string; datosNuevos: boolean }) {
  return (
    <section className="tarjeta mb" aria-labelledby="t-prueba">
      <h2 id="t-prueba">Vista previa del cambio</h2>
      <p className="sec">Calculé con tus datos de hoy dos veces, con la versión {previa.version_vigente} y con lo que propones. Nada se guardó todavía.</p>
      {previa.cambios.length === 0 ? (
        <Aviso variante="info">No cambiaste ningún parámetro.</Aviso>
      ) : (
        <ul className="lista-limpia">
          {previa.cambios.map((c) => (
            <li className="fila-dato" key={c.clave}><span>{c.nombre} <span className="cod">{c.clave}</span></span><span>{valorTexto(c.antes)} → <strong>{valorTexto(c.despues)}</strong></span></li>
          ))}
        </ul>
      )}
      {previa.antes && previa.despues ? (
        <div className="tabla-cont mt" role="region" aria-label="Efecto del cambio" tabIndex={0}>
          <table>
            <thead><tr><th scope="col">Qué</th><th scope="col" className="num">Hoy</th><th scope="col" className="num">Con el cambio</th></tr></thead>
            <tbody>
              <tr><td>Monto sugerido hoy</td><td className="num">{pesos(previa.antes.monto_sugerido_clp)}</td><td className="num">{pesos(previa.despues.monto_sugerido_clp)}</td></tr>
              <tr><td>Inventario objetivo (Σ S × costo)</td><td className="num">{pesos(previa.antes.s_por_v_clp)}</td><td className="num">{pesos(previa.despues.s_por_v_clp)}</td></tr>
              <tr><td>Quiebres esperados al año</td><td className="num">{numero(previa.antes.quiebres_esperados_anio)}</td><td className="num">{numero(previa.despues.quiebres_esperados_anio)}</td></tr>
              <tr><td>Productos que cambian de modo</td><td className="num">—</td><td className="num">{previa.cambian_modo} de {previa.productos}</td></tr>
            </tbody>
          </table>
        </div>
      ) : (
        <Aviso variante="info">Todavía no hay ventas cargadas: el cambio rige desde el primer cálculo.</Aviso>
      )}
      {previa.mayores_cambios.length > 0 && (
        <div className="tabla-cont mt" role="region" aria-label="Productos con mayor cambio" tabIndex={0}>
          <table>
            <thead><tr><th scope="col">Producto</th><th scope="col">Sucursal</th><th scope="col" className="num">Sugerido hoy</th><th scope="col" className="num">Con el cambio</th><th scope="col" className="num">Monto hoy</th><th scope="col" className="num">Con el cambio</th></tr></thead>
            <tbody>
              {previa.mayores_cambios.map((m) => (
                <tr key={`${m.codigo}-${m.sucursal}`}>
                  <td className="cod">{m.codigo}</td><td>{m.sucursal}</td>
                  <td className="num">{numero(m.sugerido_antes, 2)}</td><td className="num">{numero(m.sugerido_despues, 2)}</td>
                  <td className="num">{pesos(m.monto_antes_clp)}</td><td className="num">{pesos(m.monto_despues_clp)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {previa.cambios.length > 0 && (
        <form action={confirmar.bind(null, prueba, previa.huella, previa.huella_datos)} className="filtros mt">
          <div className="campo"><label htmlFor="motivo">Motivo del cambio</label><input id="motivo" name="motivo" type="text" required minLength={3} maxLength={250} /></div>
          {datosNuevos && (
            <label className="check"><input type="checkbox" name="datos_nuevos" value="si" /> Confirmar igual, aunque llegaron datos nuevos</label>
          )}
          <button className="btn" type="submit">Confirmar</button>
          <Link className="btn sec2" href={RUTA}>Descartar</Link>
        </form>
      )}
    </section>
  );
}

/** Los parámetros del motor de la empresa, con su rango, su vista previa y su historial (03 RF-MOT-140 a RF-MOT-142). */
export default async function ConfiguracionMotor({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string; probar?: string; datos_nuevos?: string }> }) {
  const { error, ok, probar: prueba, datos_nuevos } = await searchParams;
  const [ver, editar] = await Promise.all([puedo("motor.ver"), puedo("motor.editar")]);
  if (!ver) return <Aviso variante="info">La configuración del cálculo la ven los Administradores y Compradores de tu empresa.</Aviso>;
  const r = await llamarApi<Configuracion>("/api/v1/motor/configuracion");
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const config = r.datos;
  const p = editar ? decodificar(prueba) : null;
  const previa = p ? await llamarApi<VistaPrevia>("/api/v1/motor/configuracion/vista_previa", { metodo: "POST", cuerpo: { parametros: p.parametros, desde_version: p.desde_version ?? null } }) : null;
  const actuales = Object.fromEntries(config.parametros.map((x) => [x.clave, String(x.valor)]));
  const grupos = [...new Set(config.parametros.map((x) => x.grupo))];
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Configuración del cálculo</h1>
          <p className="sec sin-margen">
            Los parámetros con que Abasto calcula tus sugerencias. Cada cambio crea una versión nueva con su motivo; antes de confirmarlo ves su efecto con tus datos.{" "}
            <Link href="/configuracion">Volver a Configuración</Link>
          </p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {!editar && <Aviso variante="info">Solo un Administrador puede cambiar la configuración del cálculo.</Aviso>}
      {previa && !previa.ok && <Aviso variante="error">{previa.error.campos?.[0]?.mensaje ?? previa.error.mensaje}</Aviso>}
      {previa?.ok && prueba && <ResultadoPrueba previa={previa.datos} prueba={prueba} datosNuevos={datos_nuevos === "1"} />}
      <section className="tarjeta mb" aria-labelledby="t-param">
        <h2 id="t-param">Parámetros{config.version_vigente !== null && <span className="sec"> · versión {config.version_vigente}</span>}</h2>
        {/* La clave vuelve a montar el formulario con cada versión: los campos muestran siempre lo vigente. */}
        <form key={`v${config.version_vigente ?? 0}`} action={probar.bind(null, actuales)}>
          {grupos.map((g) => (
            <fieldset className="mb" key={g}>
              <legend>{g}</legend>
              <div className="form-grid">
                {config.parametros.filter((x) => x.grupo === g).map((x) => {
                  const rango = x.opciones.length ? x.opciones.join(", ") : `${valorTexto(x.minimo)} a ${valorTexto(x.maximo)}${x.unidad ? ` ${x.unidad}` : ""}`;
                  return (
                    <div className="campo" key={x.clave}>
                      <label htmlFor={x.clave}>{x.nombre}</label>
                      {!editar ? (
                        <p className="sin-margen"><strong>{valorTexto(x.valor)}</strong> {x.unidad}</p>
                      ) : x.opciones.length ? (
                        <select id={x.clave} name={x.clave} defaultValue={String(x.valor)}>
                          {x.opciones.map((o) => <option key={o} value={o}>{o}</option>)}
                        </select>
                      ) : (
                        <input id={x.clave} name={x.clave} type="text" inputMode="decimal" defaultValue={String(x.valor)} aria-describedby={`${x.clave}-ayuda`} />
                      )}
                      <span className="sec" id={`${x.clave}-ayuda`}>Rango {rango}; por defecto {valorTexto(x.defecto)}. <span className="cod">{x.clave}</span></span>
                    </div>
                  );
                })}
              </div>
            </fieldset>
          ))}
          {editar && <button className="btn" type="submit">Probar cambios</button>}
        </form>
      </section>
      <section className="tarjeta" aria-labelledby="t-hist">
        <h2 id="t-hist">Historial</h2>
        <ul className="lista-limpia">
          {config.versiones.map((v, i) => (
            <li className="fila-dato" key={v.version}>
              <span>
                <strong>Versión {v.version}</strong> · {fecha(v.creado_en)} · {v.creado_por ?? "Abasto"} · {v.motivo}
                {v.cambios.length > 0 && (
                  <div className="sec">{v.cambios.map((c) => `${c.nombre}: ${valorTexto(c.antes)} → ${valorTexto(c.despues)}`).join("; ")}</div>
                )}
              </span>
              {editar && i > 0 && (
                <form action={probarVersion.bind(null, v.version)}>
                  <button className="btn sec2 peq" type="submit">Volver a esta versión</button>
                </form>
              )}
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
