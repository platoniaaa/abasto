import Link from "next/link";
import { Fragment } from "react";

import { llamarApi } from "../../../../lib/api";
import { CampoCodigo } from "../../../CampoCodigo";
import {
  ACCION_HISTORIA,
  ALCANCE,
  ESTADO_ACCESO,
  ESTADO_EMPRESA,
  ESTADO_INTEGRACION,
  type Ficha,
  SISTEMA_VENTAS,
  fecha,
  fechaHora,
  estadoPrueba,
  haceDias,
  plan,
} from "../../../../lib/plataforma";
import {
  cambiarPlanEmpresa,
  cancelarBorradoEmpresa,
  entrarEnSoporte,
  extenderPrueba,
  guardarIntegracion,
  pedirAcceso,
  programarBorradoEmpresa,
  reactivarEmpresa,
  registrarContactoDirecto,
  suspenderEmpresa,
  terminarAcceso,
} from "../../acciones";
import { type ConectorPanel, estadoConector, fechaHora as fechaHoraConector } from "../../../../lib/integraciones";
import { Solicitud } from "../../Solicitud";

const clp = (n: number | null) => (n === null ? "—" : `$${Math.round(n).toLocaleString("es-CL")}`);

/** 01 RF-ADM-003: la ficha de una empresa, sin datos comerciales, con sus acciones. */
export default async function FichaEmpresa({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ ok?: string; error?: string }> }) {
  const { id } = await params;
  const { ok, error } = await searchParams;
  const [r, conectores] = await Promise.all([
    llamarApi<Ficha>(`/api/v1/plataforma/empresas/${id}`),
    llamarApi<{ datos: ConectorPanel[] }>(`/api/v1/plataforma/empresas/${id}/conectores`),
  ]);
  if (!r.ok) return <div className="aviso error" role="alert"><p>{r.error.mensaje}</p></div>;
  const f = r.datos;
  const e = f.empresa;
  const destino = `/plataforma/empresas/${id}`;
  const abierta = f.solicitudes.find((s) => ["solicitada", "llamada_agendada", "integrando"].includes(s.estado));
  const vigente = f.accesos_soporte.find((a) => a.vigente);
  const pedido = f.accesos_soporte.find((a) => a.estado === "solicitado");
  const enPago = ["pago", "corporativo", "una_sucursal"].includes(e.plan_codigo ?? "") || abierta?.estado === "integrando";
  const anual = f.solicitudes.find((s) => s.estado === "activo")?.periodicidad === "anual";
  const deDePago = ["pago", "corporativo", "una_sucursal"].includes(e.plan_codigo ?? "");
  const prueba = estadoPrueba(e.prueba_vence_en);
  const usos = [
    ["Sucursales activas", e.sucursales_activas, e.limite_sucursales],
    ["Usuarios (con invitaciones)", e.usuarios, e.limite_usuarios],
    ["Productos", e.productos, e.limite_productos],
  ] as const;
  return (
    <>
      <p className="sec">
        <Link href="/plataforma">Empresas</Link> ›
      </p>
      <div className="encabezado">
        <div>
          <h1>{e.nombre_fantasia}</h1>
          <p className="sec sin-margen">
            Plan {plan(e.plan_codigo)}
            {prueba && ` (${prueba.texto.toLowerCase()})`} · {ESTADO_EMPRESA[e.estado] ?? e.estado} · alta el {fecha(e.creado_en)} · última actividad {haceDias(e.ultima_actividad_en)}
          </p>
        </div>
      </div>
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}

      <div className="grid g2 mb">
        <section className="tarjeta" aria-labelledby="t-id">
          <h2 id="t-id">Identificación</h2>
          <dl className="dato-lista">
            <dt>Razón social</dt>
            <dd>{e.razon_social ?? "—"}</dd>
            <dt>RUT</dt>
            <dd>
              {e.rut ?? "—"} {e.rut_repetido && <span className="chip amarillo">RUT repetido</span>}
            </dd>
            <dt>Sistema de ventas</dt>
            <dd>{e.sistema_ventas ? SISTEMA_VENTAS[e.sistema_ventas] ?? e.sistema_ventas : "No lo ha dicho"}</dd>
            <dt>Origen</dt>
            <dd>{e.origen_alta === "asistida" ? "Alta asistida" : "Se registró sola"}</dd>
            <dt>Administradores</dt>
            <dd>
              {f.administradores.map((a) => (
                <div key={a.usuario_id}>
                  {a.nombre ?? "Sin nombre"} · {a.correo} <span className="sec">· último acceso {fecha(a.ultimo_acceso_en)}</span>
                </div>
              ))}
            </dd>
            <dt>Equipo</dt>
            <dd>
              {f.compradores} compradores · {f.encargados} encargados
            </dd>
          </dl>
        </section>
        <section className="tarjeta" aria-labelledby="t-uso">
          <h2 id="t-uso">Uso del plan</h2>
          <dl className="dato-lista">
            {usos.map(([nombre, uso, limite]) => (
              <Fragment key={nombre}>
                <dt>{nombre}</dt>
                <dd className={uso !== null && limite !== null && uso > limite ? "uso sobre" : undefined}>
                  {uso?.toLocaleString("es-CL") ?? "—"} de {limite?.toLocaleString("es-CL") ?? "—"}
                </dd>
              </Fragment>
            ))}
            <dt>Bodega central</dt>
            <dd>{e.tiene_bodega_central ? "Sí" : "No"}</dd>
            <dt>Últimos datos cargados</dt>
            <dd>{fechaHora(e.ultima_carga_aceptada_en)}</dd>
            <dt>Último cálculo</dt>
            <dd>{e.ultima_corrida_fecha_datos ? `Datos al ${fecha(e.ultima_corrida_fecha_datos)}` : "Sin cálculo"}</dd>
          </dl>
        </section>
      </div>

      {prueba && (
        <section className="tarjeta mb" aria-labelledby="t-prueba">
          <h2 id="t-prueba">Prueba</h2>
          <p className={prueba.vencida ? "texto-alerta" : undefined}>
            {prueba.texto}. {prueba.vencida ? "La empresa está en solo lectura hasta que elija plan." : "Tiene todo Abasto hasta esa fecha."}
          </p>
          <form className="form-grid" action={extenderPrueba.bind(null, id)}>
            <div className="campo">
              <label htmlFor="pd">Días a sumar</label>
              <input id="pd" name="dias" type="number" min={1} max={90} required defaultValue={15} />
            </div>
            <div className="campo">
              <label htmlFor="pm">Motivo</label>
              <input id="pm" name="motivo" required minLength={3} maxLength={300} placeholder="Por ejemplo: falta cargar el stock de una sucursal" />
            </div>
            <div>
              <button className="btn peq" type="submit">
                Extender la prueba
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="tarjeta mb" aria-labelledby="t-plan">
        <h2 id="t-plan">Plan y solicitudes</h2>
        <div className="tabla-cont" role="region" aria-label="Historia de planes" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th scope="col">Plan</th>
                <th scope="col">Desde</th>
                <th scope="col">Hasta</th>
                <th scope="col">Fin de prueba</th>
                <th scope="col" className="num">Precio mensual acordado</th>
                <th scope="col">Cobro</th>
                <th scope="col">Límites propios</th>
              </tr>
            </thead>
            <tbody>
              {f.planes.map((p) => (
                <tr key={p.id}>
                  <td>{p.plan_nombre}</td>
                  <td>{fecha(p.desde)}</td>
                  <td>{p.hasta ? fecha(p.hasta) : "Vigente"}</td>
                  <td>{p.vence_en ? fecha(p.vence_en) : "—"}</td>
                  <td className="num">{clp(p.precio_acordado_clp)}</td>
                  <td>{p.forma_cobro ?? "—"}</td>
                  <td>{Object.entries(p.limites_propios ?? {}).map(([k, v]) => `${k.replace("limite_", "")}: ${v}`).join(", ") || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {f.solicitudes.map((s) => (
          <Solicitud key={s.id} s={s} destino={destino} conEmpresa={false} />
        ))}
        {!abierta && !enPago && e.estado === "activa" && (
          <details className="mt">
            <summary>Registrar un contacto directo</summary>
            <form className="form-grid mt" action={registrarContactoDirecto.bind(null, id)}>
              <div className="campo">
                <label htmlFor="cn">Nombre de contacto</label>
                <input id="cn" name="contacto_nombre" required minLength={2} maxLength={80} />
              </div>
              <div className="campo">
                <label htmlFor="cc">Correo de contacto</label>
                <input id="cc" name="contacto_correo" type="email" required />
              </div>
              <div className="campo">
                <label htmlFor="ct">Teléfono</label>
                <input id="ct" name="contacto_telefono" type="tel" />
              </div>
              <div className="campo">
                <label htmlFor="cf">Fecha de la llamada</label>
                <input id="cf" name="fecha_llamada" type="date" required />
              </div>
              <div>
                <button className="btn peq" type="submit">
                  Registrar con la llamada agendada
                </button>
              </div>
            </form>
          </details>
        )}
      </section>

      {enPago && (
        <section className="tarjeta mb" aria-labelledby="t-int">
          <h2 id="t-int">Integración del sistema de ventas</h2>
          <p className="sec">
            Sistema declarado: <strong>{e.sistema_ventas ? SISTEMA_VENTAS[e.sistema_ventas] ?? e.sistema_ventas : "sin declarar"}</strong>. La integración la
            haces a mano mientras la empresa está integrando; solo tú ves esto.
            {f.integracion && ` Estado desde el ${fecha(f.integracion.estado_cambiado_en)}.`}
          </p>
          <h3>Conectores</h3>
          {conectores.ok && conectores.datos.datos.length > 0 ? (
            <ul className="lista-limpia">
              {conectores.datos.datos.map((c) => {
                const estado = estadoConector(c);
                return (
                  <li className="fila-dato" key={c.id}>
                    <span>
                      {c.nombre}
                      <div className="sec">
                        Última sincronización {fechaHoraConector(c.ultima_ejecucion_en)} · {c.sucursales_mapeadas} sucursales mapeadas
                        {c.ultimo_error ? ` · ${c.ultimo_error}` : ""}
                      </div>
                    </span>
                    <span className={`chip ${estado.chip}`}>{estado.texto}</span>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="sec">Sin conectores todavía.</p>
          )}
          <p className="sec">
            Para conectarla en minutos: pide acceso de soporte de <strong>ver y cambiar</strong>, entra en modo soporte y abre{" "}
            <strong>Configuración → Integraciones</strong>. El asistente pide el sistema, las credenciales, prueba la conexión y mapea las sucursales. Guía:
            docs/operacion/guia-integraciones.md.
          </p>
          <form className="form-grid" action={guardarIntegracion.bind(null, id, f.integracion?.revision ?? 0)}>
            <div className="campo">
              <label htmlFor="ie">Estado de la integración</label>
              <select id="ie" name="estado" defaultValue={f.integracion?.estado ?? "pendiente"}>
                {Object.entries(ESTADO_INTEGRACION).map(([valor, texto]) => (
                  <option key={valor} value={valor}>
                    {texto}
                  </option>
                ))}
              </select>
            </div>
            <div className="campo">
              <label htmlFor="in">Notas de la integración</label>
              <textarea id="in" name="notas" rows={3} maxLength={2000} defaultValue={f.integracion?.notas ?? ""} />
            </div>
            <CampoCodigo id="codigo-integracion" ayuda="Las credenciales y notas de la integración piden el código de tu segunda clave." />
            <div>
              <button className="btn peq" type="submit">
                Guardar integración
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="tarjeta mb" aria-labelledby="t-sop">
        <h2 id="t-sop">Acceso de soporte</h2>
        <p className="sec">Para ver los datos de la empresa necesitas que un Administrador lo autorice. Todo lo que mires queda registrado y ellos lo ven.</p>
        {vigente && (
          <div className="aviso info" role="status">
            <p>
              Acceso autorizado: {ALCANCE[vigente.alcance]} hasta el {fechaHora(vigente.vence_en)}.
            </p>
            <div className="fila-dato">
              <form action={entrarEnSoporte.bind(null, id, vigente.id)}>
                <button className="btn peq" type="submit">
                  Entrar en modo soporte
                </button>
              </form>
              <form action={terminarAcceso.bind(null, id, vigente.id, vigente.revision)}>
                <button className="btn sec2 peq" type="submit">
                  Terminar ahora
                </button>
              </form>
            </div>
          </div>
        )}
        {pedido && <p>Pediste acceso ({ALCANCE[pedido.alcance]}, {pedido.duracion_horas} horas). Espera a que la empresa responda; vence el {fechaHora(pedido.solicitud_vence_en)}.</p>}
        {!vigente && !pedido && e.estado === "activa" && (
          <form className="form-grid" action={pedirAcceso.bind(null, id)}>
            <div className="campo">
              <label htmlFor="am">Motivo</label>
              <input id="am" name="motivo" required minLength={10} maxLength={500} defaultValue={abierta?.estado === "integrando" ? "Configurar la cuenta para el plan Pago" : ""} />
            </div>
            <div className="campo">
              <label htmlFor="aa">Alcance</label>
              <select id="aa" name="alcance" defaultValue={abierta?.estado === "integrando" ? "lectura_escritura" : "lectura"}>
                <option value="lectura">Solo ver</option>
                <option value="lectura_escritura">Ver y cambiar</option>
              </select>
            </div>
            <div className="campo">
              <label htmlFor="ad">Duración (horas)</label>
              <input id="ad" name="duracion_horas" type="number" min={1} max={720} defaultValue={72} />
            </div>
            <div>
              <button className="btn peq" type="submit">
                Pedir acceso
              </button>
            </div>
          </form>
        )}
        {f.accesos_soporte.length > 0 && (
          <div className="tabla-cont mt" role="region" aria-label="Accesos de soporte" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th scope="col">Pedido</th>
                  <th scope="col">Estado</th>
                  <th scope="col">Alcance</th>
                  <th scope="col">Motivo</th>
                  <th scope="col">Vence</th>
                </tr>
              </thead>
              <tbody>
                {f.accesos_soporte.map((a) => (
                  <tr key={a.id}>
                    <td>{fechaHora(a.creado_en)}</td>
                    <td>{ESTADO_ACCESO[a.estado] ?? a.estado}</td>
                    <td>{ALCANCE[a.alcance]}</td>
                    <td>{a.motivo}</td>
                    <td>{fechaHora(a.vence_en)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="tarjeta mb" aria-labelledby="t-cuenta">
        <h2 id="t-cuenta">Cuenta y condiciones</h2>
        {deDePago && (
          <form className="form-grid" action={cambiarPlanEmpresa.bind(null, id)} aria-label="Bajar de plan o cambiar condiciones">
            <div className="campo">
              <label htmlFor="cp-plan">Plan</label>
              <select id="cp-plan" name="plan_codigo" defaultValue="">
                <option value="">Mismo plan ({plan(e.plan_codigo)})</option>
                {e.plan_codigo === "corporativo" && <option value="pago">Bajar a Premium</option>}
                {e.plan_codigo !== "una_sucursal" && <option value="una_sucursal">Bajar a 1 sucursal</option>}
              </select>
            </div>
            <div className="campo">
              <label htmlFor="cp-precio">Precio mensual acordado (CLP sin IVA{anual ? "; se cobran 12 meses" : ""}; vacío = igual)</label>
              <input id="cp-precio" name="precio_acordado_clp" type="number" min={0} step={1} />
            </div>
            <div className="campo">
              <label htmlFor="cp-cobro">Forma de cobro</label>
              <select id="cp-cobro" name="forma_cobro" defaultValue="">
                <option value="">Igual</option>
                <option value="transferencia">Transferencia</option>
                <option value="factura">Factura</option>
              </select>
            </div>
            <div className="campo">
              <label htmlFor="cp-us">Usuarios (vacío = igual)</label>
              <input id="cp-us" name="limite_usuarios" type="number" min={1} />
            </div>
            <div className="campo">
              <label htmlFor="cp-mo">Motivo</label>
              <input id="cp-mo" name="motivo" required minLength={3} maxLength={300} />
            </div>
            <div>
              <button className="btn sec2 peq" type="submit">
                Guardar plan y condiciones
              </button>
            </div>
          </form>
        )}
        {e.estado === "activa" && (
          <form className="form-grid" action={suspenderEmpresa.bind(null, id, e.revision)} aria-label="Suspender la empresa">
            <div className="campo">
              <label htmlFor="su-m">Motivo de la suspensión</label>
              <select id="su-m" name="motivo_suspension" required>
                <option value="falta_de_pago">Falta de pago</option>
                <option value="pedido_del_cliente">Pedido del cliente</option>
                <option value="uso_indebido">Uso indebido</option>
                <option value="otro">Otro</option>
              </select>
            </div>
            <div className="campo">
              <label htmlFor="su-t">Detalle (con «Otro»)</label>
              <input id="su-t" name="motivo_suspension_texto" maxLength={300} />
            </div>
            <div>
              <button className="btn sec2 peq" type="submit">
                Suspender la empresa
              </button>
            </div>
          </form>
        )}
        {e.estado === "suspendida" && (
          <form action={reactivarEmpresa.bind(null, id, e.revision)}>
            <button className="btn peq" type="submit">
              Reactivar la empresa
            </button>
          </form>
        )}
      </section>

      <section className="tarjeta mb" aria-labelledby="t-borrado">
        <h2 id="t-borrado">Borrado de la empresa</h2>
        {e.estado === "por_eliminar" ? (
          <>
            <p>
              La {e.eliminacion_pedida_por_tipo === "super_admin" ? "programaste tú a pedido escrito" : "pidió un Administrador"} el{" "}
              {fechaHora(e.eliminacion_pedida_en)}. Los datos se borran el <strong>{fechaHora(e.eliminacion_programada_en)}</strong> y no se puede
              deshacer. Hasta entonces nadie de la empresa entra.
            </p>
            {e.estado_antes_de_eliminar === "suspendida" && <p className="sec">Estaba suspendida: al cancelar vuelve suspendida.</p>}
            <form className="form-grid" action={cancelarBorradoEmpresa.bind(null, id, e.revision)}>
              <CampoCodigo id="codigo-cancelar-borrado" ayuda="Cancelar el borrado pide el código de tu segunda clave." />
              <div>
                <button className="btn peq" type="submit">
                  Cancelar el borrado
                </button>
              </div>
            </form>
          </>
        ) : (
          <details>
            <summary>Programar el borrado a pedido escrito de la empresa</summary>
            <form className="form-grid mt" action={programarBorradoEmpresa.bind(null, id, e.revision)}>
              <div className="campo">
                <label htmlFor="bo-m">Motivo</label>
                <input id="bo-m" name="motivo" required minLength={3} maxLength={300} />
              </div>
              <div className="campo">
                <label htmlFor="bo-r">Código del pedido escrito (PED-AAAAMMDD-NN, sin nombres)</label>
                <input id="bo-r" name="referencia_pedido_escrito" required pattern="PED-[0-9]{8}-[0-9]{2,4}" placeholder="PED-20261030-01" />
              </div>
              <div className="campo">
                <label htmlFor="bo-n">Escribe el nombre tal como aparece: {e.nombre_fantasia}</label>
                <input id="bo-n" name="confirmacion_nombre" required maxLength={80} autoComplete="off" />
              </div>
              <CampoCodigo id="codigo-borrado" ayuda="Programar el borrado pide el código de tu segunda clave." />
              <div>
                <button className="btn peligro peq" type="submit">
                  Programar el borrado
                </button>
              </div>
            </form>
          </details>
        )}
      </section>

      <section className="tarjeta" aria-labelledby="t-his">
        <h2 id="t-his">Historia</h2>
        {f.historia.length === 0 && <p className="sec">Sin acciones de plataforma todavía.</p>}
        <ul className="lista-limpia">
          {f.historia.map((h, i) => (
            <li key={i}>
              {fechaHora(h.instante)} · {ACCION_HISTORIA[h.accion] ?? h.accion}
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
