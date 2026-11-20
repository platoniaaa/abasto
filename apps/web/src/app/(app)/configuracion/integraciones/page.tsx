// Integraciones (02 RF-DAT-200 a RF-DAT-204): el asistente para conectar el sistema de ventas y stock del cliente en minutos.
// Lo usa el Administrador o el fundador en modo soporte (lectura y escritura) durante la puesta en marcha de Premium o Corporativo.
// Pasos: 1) elegir el sistema, 2) pegar credenciales, 3) probar la conexión y mapear sucursales, 4) primera sincronización.

import Link from "next/link";

import { llamarApi } from "../../../../lib/api";
import { obtenerAuth } from "../../../../lib/auth/servidor";
import {
  type Conector,
  DISPARO,
  estadoConector,
  type FichaConector,
  FRECUENCIAS,
  fechaHora,
  type Prueba,
  RESULTADO,
  TIPO_DATO,
} from "../../../../lib/integraciones";
import {
  activar,
  cambiarCredenciales,
  crearConector,
  crearReceptor,
  eliminar,
  guardarFuentes,
  mapearYActivar,
  rotarSecreto,
  sincronizarAhora,
} from "./acciones";
import { Secreto } from "./Secreto";

type Consulta = { id?: string; nuevo?: string; paso?: string; ok?: string; error?: string };

function Pasos({ actual }: { actual: number }) {
  const pasos = ["Elegir el sistema", "Pegar credenciales", "Probar y mapear sucursales", "Primera sincronización"];
  return (
    <ol className="pasos-asistente" aria-label="Pasos para conectar">
      {pasos.map((p, i) => (
        <li key={p} aria-current={i + 1 === actual ? "step" : undefined} className={i + 1 < actual ? "hecho" : i + 1 === actual ? "actual" : ""}>
          {i + 1}. {p}
        </li>
      ))}
    </ol>
  );
}

function CamposCredenciales({ ficha, prefijo = "" }: { ficha: FichaConector; prefijo?: string }) {
  return (
    <>
      {ficha.credenciales.map((c) => (
        <div className="campo" key={c.nombre}>
          <label htmlFor={`${prefijo}cred_${c.nombre}`}>
            {c.etiqueta}
            {!c.obligatorio && " (opcional)"}
          </label>
          <input
            id={`${prefijo}cred_${c.nombre}`}
            name={`cred_${c.nombre}`}
            type="password"
            autoComplete="off"
            required={c.obligatorio}
            maxLength={2000}
            aria-describedby={`${prefijo}ayuda_${c.nombre}`}
          />
          <small id={`${prefijo}ayuda_${c.nombre}`} className="sec">
            {c.ayuda}
          </small>
        </div>
      ))}
    </>
  );
}

function CamposFuentes({ conector }: { conector?: Conector }) {
  const actuales = Object.fromEntries((conector?.configuracion.fuentes ?? []).map((f) => [f.tipo, f.url ?? f.carpeta ?? ""]));
  return (
    <fieldset className="campo">
      <legend>Dónde deja el sistema cada exportación (un enlace https o una carpeta de la empresa)</legend>
      {["productos", "proveedores", "stock", "ventas"].map((t) => (
        <div className="campo" key={t}>
          <label htmlFor={`fuente_${t}`}>{TIPO_DATO[t]}</label>
          <input id={`fuente_${t}`} name={`fuente_${t}`} type="text" maxLength={500} defaultValue={actuales[t] ?? ""} placeholder="https://… o nombre de carpeta" />
        </div>
      ))}
    </fieldset>
  );
}

function Frecuencia({ valor }: { valor: number }) {
  return (
    <div className="campo">
      <label htmlFor="frecuencia_minutos">Cada cuánto sincronizar</label>
      <select id="frecuencia_minutos" name="frecuencia_minutos" defaultValue={String(valor)}>
        {FRECUENCIAS.map(([m, t]) => (
          <option key={m} value={m}>
            {t}
          </option>
        ))}
      </select>
    </div>
  );
}

function Bitacora({ ejecuciones }: { ejecuciones: NonNullable<Conector["ejecuciones"]> }) {
  if (!ejecuciones.length) return <p className="sec">Todavía no hay sincronizaciones.</p>;
  return (
    <ul className="lista-limpia">
      {ejecuciones.map((e) => {
        const r = RESULTADO[e.resultado] ?? { texto: e.resultado, chip: "gris" };
        return (
          <li key={e.id} className="fila-dato bitacora">
            <details>
              <summary>
                <span className={`chip ${r.chip}`}>{r.texto}</span> {DISPARO[e.disparo] ?? e.disparo} · {fechaHora(e.iniciada_en)}
                {e.mensaje_error && <span className="sec"> · {e.mensaje_error}</span>}
              </summary>
              {e.detalle.mensaje && <p className="sec">{e.detalle.mensaje}</p>}
              {(e.detalle.tipos ?? []).map((t, i) => (
                <div key={`${t.tipo}-${i}`} className="sec">
                  <strong>{TIPO_DATO[t.tipo] ?? t.tipo}:</strong> {t.leidas} leídas, {t.guardadas} guardadas{t.omitidas ? `, ${t.omitidas} omitidas` : ""}.
                  {[...t.avisos, ...t.errores].slice(0, 8).map((m) => (
                    <div key={m}>· {m}</div>
                  ))}
                </div>
              ))}
            </details>
          </li>
        );
      })}
    </ul>
  );
}

async function Mapear({ conector }: { conector: Conector }) {
  const p = await llamarApi<Prueba>(`/api/v1/conectores/${conector.id}/probar`, { metodo: "POST" });
  if (!p.ok || !p.datos.ok) {
    const motivo = p.ok ? p.datos.mensaje : p.error.mensaje;
    return (
      <section className="tarjeta mb" aria-labelledby="t-prueba">
        <Pasos actual={3} />
        <h2 id="t-prueba">La conexión no funcionó</h2>
        <div className="aviso error" role="alert">
          <p>{motivo}</p>
        </div>
        <h3>Pega las credenciales de nuevo</h3>
        <form action={cambiarCredenciales.bind(null, conector.id, conector.ficha.credenciales.map((c) => c.nombre))} className="form-grid">
          <CamposCredenciales ficha={conector.ficha} />
          <div>
            <button className="btn" type="submit">
              Guardar y probar de nuevo
            </button>
          </div>
        </form>
      </section>
    );
  }
  // La prueba anota `conexion_probada_en` y eso sube la revisión del conector: el formulario lleva la revisión de después de
  // probar, o el PATCH del mapeo choca siempre con «Alguien cambió esto mientras lo editabas».
  const fresco = await llamarApi<Conector>(`/api/v1/conectores/${conector.id}`);
  const revision = fresco.ok ? fresco.datos.revision : conector.revision;
  const sucursales = conector.sucursales_abasto ?? [];
  return (
    <section className="tarjeta mb" aria-labelledby="t-mapear">
      <Pasos actual={3} />
      <h2 id="t-mapear">Conexión lista: {p.datos.mensaje}</h2>
      <p className="sec">
        Elige a qué sucursal de Abasto corresponde cada sucursal o bodega del sistema. Ya propusimos las que se parecen por nombre; lo que quede en «No
        traer» no se sincroniza.
      </p>
      <form action={mapearYActivar.bind(null, conector.id, revision, p.datos.sucursales_externas.map((s) => s.id))} className="form-grid">
        {p.datos.sucursales_externas.map((s) => (
          <div className="campo" key={s.id}>
            <label htmlFor={`suc_${s.id}`}>
              {s.nombre} <span className="cod">{s.id}</span>
            </label>
            <select id={`suc_${s.id}`} name={`suc_${s.id}`} defaultValue={p.datos.mapeo_propuesto[s.id] ?? ""}>
              <option value="">No traer</option>
              {sucursales.map((a) => (
                <option key={a.codigo} value={a.codigo}>
                  {a.nombre} ({a.codigo})
                </option>
              ))}
            </select>
          </div>
        ))}
        <Frecuencia valor={conector.frecuencia_minutos} />
        <div>
          <button className="btn" type="submit">
            Guardar y hacer la primera sincronización
          </button>
        </div>
      </form>
    </section>
  );
}

async function Detalle({ id, paso }: { id: string; paso?: string }) {
  const r = await llamarApi<Conector>(`/api/v1/conectores/${id}`);
  if (!r.ok) return <div className="aviso error" role="alert"><p>{r.error.mensaje}</p></div>;
  const c = r.datos;
  if (paso === "mapear" && c.ficha.con_api) return <Mapear conector={c} />;
  const estado = estadoConector(c);
  const campos = c.ficha.credenciales.map((x) => x.nombre);
  const origen = obtenerAuth().config.urlApi;
  return (
    <>
      <section className="tarjeta mb" aria-labelledby="t-con">
        <div className="encabezado">
          <h2 id="t-con">
            {c.nombre} <span className={`chip ${estado.chip}`}>{estado.texto}</span>
          </h2>
        </div>
        <ul className="lista-limpia">
          <li className="fila-dato"><span>Última sincronización</span><span>{fechaHora(c.ultima_ejecucion_en)}</span></li>
          <li className="fila-dato"><span>Última que salió bien</span><span>{fechaHora(c.ultima_exitosa_en)}</span></li>
          <li className="fila-dato"><span>Próxima</span><span>{c.activo ? fechaHora(c.proxima_ejecucion_en) : "Pausado"}</span></li>
          {c.credenciales_pista && <li className="fila-dato"><span>Credencial guardada</span><span className="cod">{c.credenciales_pista}</span></li>}
          {c.ficha.con_api && <li className="fila-dato"><span>Sucursales mapeadas</span><span>{Object.keys(c.mapeo_sucursales).length}</span></li>}
          {c.receptor && <li className="fila-dato"><span>Dirección del receptor</span><span className="cod">{origen}{c.receptor.ruta}</span></li>}
        </ul>
        {c.ultimo_error && (
          <div className={`aviso ${c.fallas_seguidas ? "error" : "alerta"}`} role="status">
            <p>{c.ultimo_error}</p>
          </div>
        )}
        <div className="acciones-fila mt">
          {c.tipo !== "webhook" && (
            <form action={sincronizarAhora.bind(null, c.id)}>
              <button className="btn" type="submit">Sincronizar ahora</button>
            </form>
          )}
          {c.ficha.con_api && (
            <Link className="btn sec2" href={`/configuracion/integraciones?id=${c.id}&paso=mapear`}>
              Probar conexión y mapear sucursales
            </Link>
          )}
          <form action={activar.bind(null, c.id, c.revision, !c.activo)}>
            <button className="btn sec2" type="submit">{c.activo ? "Pausar" : "Activar"}</button>
          </form>
        </div>
      </section>

      {c.tipo === "archivo" && (
        <section className="tarjeta mb" aria-labelledby="t-fuentes">
          <h2 id="t-fuentes">Fuentes de archivos</h2>
          <form action={guardarFuentes.bind(null, c.id, c.revision)} className="form-grid">
            <CamposFuentes conector={c} />
            <Frecuencia valor={c.frecuencia_minutos} />
            <div><button className="btn sec2" type="submit">Guardar fuentes</button></div>
          </form>
        </section>
      )}

      <section className="tarjeta mb" aria-labelledby="t-bit">
        <h2 id="t-bit">Bitácora</h2>
        <Bitacora ejecuciones={c.ejecuciones ?? []} />
      </section>

      <section className="tarjeta mb" aria-labelledby="t-avz">
        <h2 id="t-avz">Credenciales y más</h2>
        {c.tipo === "webhook" ? (
          <Secreto accion={rotarSecreto.bind(null, c.id)} boton="Rotar secreto de firma" origen={origen} />
        ) : c.ficha.credenciales.length > 0 ? (
          <details>
            <summary>Cambiar credenciales</summary>
            <form action={cambiarCredenciales.bind(null, c.id, campos)} className="form-grid">
              <CamposCredenciales ficha={c.ficha} prefijo="cambio_" />
              <div><button className="btn sec2" type="submit">Guardar credenciales</button></div>
            </form>
          </details>
        ) : null}
        <details className="mt">
          <summary>Eliminar conector</summary>
          <p className="sec">Se borran sus credenciales y su bitácora. Los datos que ya trajo se quedan en Abasto.</p>
          <form action={eliminar.bind(null, c.id, c.revision)}>
            <button className="btn peligro peq" type="submit">Eliminar</button>
          </form>
        </details>
      </section>
    </>
  );
}

async function Nuevo({ tipo }: { tipo: string }) {
  const r = await llamarApi<FichaConector[]>("/api/v1/conectores/catalogo");
  if (!r.ok) return <div className="aviso error" role="alert"><p>{r.error.mensaje}</p></div>;
  const ficha = r.datos.find((f) => f.tipo === tipo);
  if (!ficha) return <div className="aviso error" role="alert"><p>Ese sistema no está en la lista.</p></div>;
  return (
    <section className="tarjeta mb" aria-labelledby="t-nuevo">
      <Pasos actual={2} />
      <h2 id="t-nuevo">Conectar {ficha.nombre}</h2>
      <p className="sec">{ficha.descripcion}</p>
      <ol>
        {ficha.pasos.map((p) => (
          <li key={p}>{p}</li>
        ))}
      </ol>
      {ficha.tipo === "webhook" ? (
        <Secreto accion={crearReceptor} boton="Crear receptor" origen={obtenerAuth().config.urlApi} />
      ) : (
        <form action={crearConector.bind(null, ficha.tipo, ficha.credenciales.map((c) => c.nombre))} className="form-grid">
          <CamposCredenciales ficha={ficha} />
          {ficha.tipo === "archivo" && <CamposFuentes />}
          {ficha.con_api && (
            <div className="campo">
              <label htmlFor="dias_historia_inicial">Días de ventas a traer la primera vez</label>
              <input id="dias_historia_inicial" name="dias_historia_inicial" type="number" min={1} max={730} defaultValue={90} />
            </div>
          )}
          <div>
            <button className="btn" type="submit">
              {ficha.con_api ? "Guardar y probar la conexión" : "Crear conector"}
            </button>
          </div>
        </form>
      )}
      <p className="sec mt">
        <Link href="/configuracion/integraciones">Volver</Link>
      </p>
    </section>
  );
}

export default async function Integraciones({ searchParams }: { searchParams: Promise<Consulta> }) {
  const { id, nuevo, paso, ok, error } = await searchParams;
  const [lista, catalogo] = await Promise.all([
    llamarApi<{ datos: Conector[] }>("/api/v1/conectores"),
    llamarApi<FichaConector[]>("/api/v1/conectores/catalogo"),
  ]);
  if (!lista.ok) {
    const sinPlan = lista.error.codigo === "FUNCION_NO_HABILITADA";
    return (
      <>
        <h1>Integraciones</h1>
        <div className={`aviso ${sinPlan ? "alerta" : "error"}`} role="status">
          <p>{sinPlan ? "La conexión automática con tu sistema de ventas es parte de los planes Premium y Corporativo." : lista.error.mensaje}</p>
          {sinPlan && <Link href="/plan">Ver planes</Link>}
        </div>
      </>
    );
  }
  const usados = new Set(lista.datos.datos.map((c) => c.tipo));
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Integraciones</h1>
          <p className="sec sin-margen">
            Conecta el sistema de ventas y stock para que Abasto tenga los datos al día sin subir planillas. <Link href="/configuracion">Configuración</Link>
          </p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}

      {id ? (
        <Detalle id={id} paso={paso} />
      ) : nuevo ? (
        <Nuevo tipo={nuevo} />
      ) : (
        <>
          {lista.datos.datos.length > 0 && (
            <section className="tarjeta mb" aria-labelledby="t-mios">
              <h2 id="t-mios">Conectados</h2>
              <ul className="lista-limpia">
                {lista.datos.datos.map((c) => {
                  const e = estadoConector(c);
                  return (
                    <li className="fila-dato" key={c.id}>
                      <span>
                        <Link href={`/configuracion/integraciones?id=${c.id}`}>{c.nombre}</Link>
                        <div className="sec">Última sincronización: {fechaHora(c.ultima_ejecucion_en)}{c.ultimo_error ? ` · ${c.ultimo_error}` : ""}</div>
                      </span>
                      <span className={`chip ${e.chip}`}>{e.texto}</span>
                    </li>
                  );
                })}
              </ul>
            </section>
          )}
          <section className="tarjeta mb" aria-labelledby="t-elegir">
            <Pasos actual={1} />
            <h2 id="t-elegir">Conectar un sistema</h2>
            <div className="tarjetas-conector">
              {(catalogo.ok ? catalogo.datos : []).map((f) => (
                <div className="tarjeta-conector" key={f.tipo}>
                  <h3>{f.nombre}</h3>
                  <p className="sec">{f.descripcion}</p>
                  {usados.has(f.tipo) ? (
                    <span className="chip gris">Ya conectado</span>
                  ) : (
                    <Link className="btn peq" href={`/configuracion/integraciones?nuevo=${f.tipo}`}>
                      Conectar
                    </Link>
                  )}
                </div>
              ))}
            </div>
          </section>
        </>
      )}
    </>
  );
}
