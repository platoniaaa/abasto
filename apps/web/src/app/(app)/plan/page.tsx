import "./plan.css";

import type { Metadata } from "next";
import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";
import { Fragment } from "react";

import { llamarApi } from "../../../lib/api";
import { sesionActual } from "../../../lib/auth/sesion";
import { AVISO_PILOTO_PLAN, mensajeContratado } from "../../../lib/piloto";
import type { Cupo } from "../../../lib/entrada";
import { type CodigoPlan, GRATIS, NOMBRE_PLAN, PLANES, PREMIUM_AGREGA, type Precios, textoPrecio } from "../../../lib/planes";
import { ALCANCE, ESTADO_ACCESO, fecha, fechaHora } from "../../../lib/plataforma";
import { type CobroMensual, SeccionCobro } from "../../../componentes/plan/Cobro";

export const metadata: Metadata = { title: "Plan y soporte" };

type Solicitud = { id: string; estado: string; plan_codigo: string; fecha_llamada: string | null; contacto_correo: string; revision: number };
type PlanElegible = {
  codigo: string;
  nombre: string;
  limite_sucursales: number;
  limite_usuarios: number;
  limite_productos: number;
  red_multisucursal: boolean;
  canales_mensajeria: boolean;
  conectores: boolean;
};
type Pendiente = { id: string; plan_codigo: string; periodicidad: string; transferencia_confirmar_antes_de: string };
type Plan = {
  plan_codigo: string;
  codigo_asignado: string | null;
  por_integracion: boolean;
  limites: Record<string, number | null>;
  uso: Record<string, number> | null;
  /** Los siete límites suaves con su uso (Gratis para siempre, 25-11-2026). */
  cupos?: Cupo[];
  solicitud_abierta: Solicitud | null;
  puede_pedir_pago: boolean;
  planes_elegibles: PlanElegible[];
  precios: Precios | null;
  enlace_agenda: string | null;
  transferencia_pendiente: Pendiente | null;
  transferencia_datos: string | null;
  transferencia_monto: string | null;
  transferencia_referencia: string | null;
  transferencia_comprobante: string | null;
  /** Cobro mensual (spec 2026-11-27-cobro): nulo con el cobro apagado y sin nada pendiente. */
  cobro_mensual?: CobroMensual | null;
  puede_cancelar?: boolean;
  /** Cancelar (spec 2026-12-16): el último día que seguiría el plan si cancela hoy; nulo si vuelve a Gratis al instante. */
  si_cancela_hasta?: string | null;
  /** Cancelar un plan nuevo sin haberlo pagado devuelve al que tenía pagado: su código. */
  si_cancela_vuelve_a?: string | null;
  /** Ya canceló: el último día de su plan. */
  cancelado_hasta?: string | null;
};
type Acceso = {
  id: string;
  estado: string;
  alcance: string;
  motivo: string;
  duracion_horas: number;
  vence_en: string | null;
  creado_en: string;
  vigente: boolean;
  lecturas: number;
  revision: number;
};

const texto = (d: FormData, n: string) => String(d.get(n) ?? "").trim() || null;

function volver(r: { ok: boolean; error?: { mensaje: string; campos?: { mensaje: string }[] } }, ok: string): never {
  redirect(r.ok ? `/plan?ok=${encodeURIComponent(ok)}` : `/plan?error=${encodeURIComponent(r.error?.campos?.[0]?.mensaje ?? r.error?.mensaje ?? "Algo falló.")}`);
}

/** «Contratar» (01 RF-PLAT-073.CA4): mensual o anual; Premium y Corporativo siguen a la agenda propia (RF-PLAT-074). */
async function contratar(datos: FormData) {
  "use server";
  const codigo = texto(datos, "plan_codigo") ?? "pago";
  const r = await llamarApi<{ estado: string }>("/api/v1/solicitudes_plan_pago/contratar", {
    metodo: "POST",
    idempotencia: randomUUID(),
    cuerpo: {
      plan_codigo: codigo,
      periodicidad: texto(datos, "periodicidad") ?? "mensual",
      contacto_nombre: texto(datos, "contacto_nombre"),
      contacto_correo: texto(datos, "contacto_correo"),
      contacto_telefono: texto(datos, "contacto_telefono"),
      sucursales_estimadas: texto(datos, "sucursales_estimadas") ? Number(texto(datos, "sucursales_estimadas")) : undefined,
      notas_cliente: texto(datos, "notas_cliente"),
    },
  });
  // Premium y Corporativo: altiro a elegir la hora de la reunión de puesta en marcha (01 RF-PLAT-074.CA2).
  if (r.ok && r.datos.estado === "solicitada") redirect(`/plan/agendar?ok=${encodeURIComponent(`${mensajeContratado(NOMBRE_PLAN[codigo] ?? codigo)} Ahora elige la hora de tu reunión de puesta en marcha.`)}`);
  volver(r, `${mensajeContratado(NOMBRE_PLAN[codigo] ?? codigo)} Te mandamos un correo a ${texto(datos, "contacto_correo")} con los pasos.`);
}

async function retirar(id: string, revision: number) {
  "use server";
  volver(await llamarApi(`/api/v1/solicitudes_plan_pago/${id}/retirar`, { metodo: "POST", revision, idempotencia: randomUUID() }), "Retiramos tu solicitud.");
}

/** El cliente cancela: su plan sigue hasta el último día pagado y después es Gratis, sin perder datos (spec 2026-12-16). */
async function cancelarPlan(datos: FormData) {
  "use server";
  if (datos.get("confirmo") !== "si") redirect(`/plan?error=${encodeURIComponent("Marca la casilla para confirmar que quieres cancelar.")}`);
  const r = await llamarApi<{ ultimo_dia: string | null; vuelve_a: string | null }>("/api/v1/plan/cancelar", { metodo: "POST", idempotencia: randomUUID(), cuerpo: { motivo: texto(datos, "motivo") } });
  const hasta = r.ok ? r.datos.ultimo_dia : null;
  const vuelveA = r.ok ? r.datos.vuelve_a : null;
  volver(
    r,
    hasta && vuelveA
      ? `Listo: vuelves a ${NOMBRE_PLAN[vuelveA] ?? vuelveA}, que tienes pagado hasta el ${fecha(hasta)}. No habrá cobros nuevos.`
      : hasta
      ? `Listo, cancelaste tu plan. Sigue activo hasta el ${fecha(hasta)} y no habrá cobros nuevos.`
      : "Listo: tu empresa volvió al plan Gratis. Tus datos y tu configuración quedan guardados.",
  );
}

/** Se arrepiente antes del último día: el plan queda como estaba (spec 2026-12-16). */
async function seguirConElPlan() {
  "use server";
  volver(await llamarApi("/api/v1/plan/seguir", { metodo: "POST", idempotencia: randomUUID() }), "Listo: sigues con tu plan, como antes de cancelar.");
}

async function decidir(id: string, revision: number, paso: "autorizar" | "rechazar" | "revocar", datos: FormData) {
  "use server";
  const cuerpo = paso === "autorizar" ? { alcance: texto(datos, "alcance") ?? undefined } : undefined;
  const listo = { autorizar: "Autorizaste el acceso.", rechazar: "Rechazaste el pedido.", revocar: "Cortaste el acceso." }[paso];
  volver(await llamarApi(`/api/v1/accesos_soporte/${id}/${paso}`, { metodo: "POST", cuerpo, revision, idempotencia: randomUUID() }), listo);
}

const CUPOS: Record<Cupo["clave"], string> = {
  limite_sucursales: "Sucursales activas",
  limite_usuarios: "Usuarios",
  limite_productos: "Productos",
  limite_proveedores: "Proveedores",
  limite_cargas_mes: "Cargas de Excel este mes",
  limite_mensajes_abastin_mes: "Mensajes con Abasto este mes",
  historial_meses: "Meses de historial",
};

/** «3 de 10», o, si ya tiene más de lo que el plan muestra (por ejemplo 5 meses de historial con tope de 3), «Ves 3 de tus 5». */
function textoCupo(c: Pick<Cupo, "limite" | "usado">): string {
  const usado = c.usado.toLocaleString("es-CL");
  if (c.limite === null) return `${usado} (sin límite)`;
  const limite = c.limite.toLocaleString("es-CL");
  return c.usado > c.limite ? `Ves ${limite} de tus ${usado}` : `${usado} de ${limite}`;
}

/** Lo que incluye cada plan de pago: lo mismo que dice la portada (`PLANES`), para no prometer dos cosas distintas. Un plan que la
 * portada no conoce se describe con sus límites. */
function incluyeDe(x: PlanElegible): string[] {
  const publico = PLANES.find((p) => p.codigo === x.codigo);
  if (publico) return publico.incluye;
  return [
    x.limite_sucursales === 1 ? "1 sucursal" : `Hasta ${x.limite_sucursales} sucursales`,
    `${x.limite_usuarios} usuarios y hasta ${x.limite_productos.toLocaleString("es-CL")} productos`,
  ];
}

/** "Plan y uso" con la solicitud de Pago (01 RF-PLAT-065, 070, 071) y "Seguridad › Acceso de soporte" (RF-PLAT-090). */
export default async function PlanYSoporte({ searchParams }: { searchParams: Promise<{ ok?: string; error?: string }> }) {
  const { ok, error } = await searchParams;
  const [sesion, p, a] = await Promise.all([sesionActual(), llamarApi<Plan>("/api/v1/plan"), llamarApi<Acceso[]>("/api/v1/accesos_soporte")]);
  if (!p.ok) return <div className="aviso error" role="alert"><p>{p.error.mensaje}</p></div>;
  const plan = p.datos;
  const s = plan.solicitud_abierta;
  const porDefecto = (plan.planes_elegibles.find((x) => x.codigo === "pago") ?? plan.planes_elegibles[0])?.codigo;
  const accesos = a.ok ? a.datos : [];
  const pedido = accesos.find((x) => x.estado === "solicitado");
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Plan y soporte</h1>
          <p className="sec sin-margen">
            {["gratis", "prueba"].includes(plan.codigo_asignado ?? "") ? (
              <>
                Tu plan es <strong>{GRATIS.titulo}</strong>: sin tarjeta y sin fecha de término.
              </>
            ) : (
              <>
                Tu plan es <strong>{NOMBRE_PLAN[plan.codigo_asignado ?? ""] ?? plan.codigo_asignado}</strong>.
              </>
            )}
            {plan.por_integracion && ` Estamos configurando tu cuenta: ya tienes las funciones de ${NOMBRE_PLAN[plan.plan_codigo] ?? plan.plan_codigo}.`}
          </p>
        </div>
      </div>
      {AVISO_PILOTO_PLAN && !plan.transferencia_pendiente && <div className="aviso info" role="note"><p>{AVISO_PILOTO_PLAN}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {plan.cancelado_hasta && (
        <div className="aviso info" role="status">
          <p>
            Cancelaste tu plan. Sigue activo hasta el <strong>{fecha(plan.cancelado_hasta)}</strong>
            {s ? "." : "; después tu empresa vuelve al plan Gratis y no habrá cobros nuevos."} Tus datos quedan guardados.
          </p>
          {s ? (
            <p>
              Pediste cambiarte a {NOMBRE_PLAN[s.plan_codigo] ?? s.plan_codigo}. Si prefieres seguir con tu plan,{" "}
              {s.estado === "integrando" ? "escríbenos." : "primero retira esa solicitud."}
            </p>
          ) : (
            <form action={seguirConElPlan}>
              <button className="btn sec2 peq" type="submit">
                Seguir con mi plan
              </button>
            </form>
          )}
        </div>
      )}
      {pedido && (
        <div className="aviso alerta" role="status">
          <p>
            El equipo de Abasto pide acceso a los datos de tu empresa: {pedido.motivo}. Alcance: {ALCANCE[pedido.alcance]}. Duración: {pedido.duracion_horas} horas.
          </p>
        </div>
      )}
      <section className="tarjeta mb" aria-labelledby="t-uso">
        <h2 id="t-uso">Lo que usas</h2>
        <dl className="dato-lista">
          {(plan.cupos ?? []).map((c) => (
            <Fragment key={c.clave}>
              <dt>{CUPOS[c.clave]}</dt>
              <dd>
                <span className={c.alcanzado ? "cupo-uso tope" : "cupo-uso"}>{textoCupo(c)}</span>
                {c.alcanzado && c.texto && <span className="sec cupo-texto">{c.texto}</span>}
              </dd>
            </Fragment>
          ))}
        </dl>
        <p className="sec sin-margen">Al llegar a un límite no se borra nada y lo esencial sigue funcionando: tus sugerencias, órdenes y stock.</p>
      </section>
      <SeccionCobro cobro={plan.cobro_mensual ?? null} />
      <section className="tarjeta mb" aria-labelledby="t-premium">
        <h2 id="t-premium">Lo que agrega Premium</h2>
        <p className="sin-margen">{PREMIUM_AGREGA}</p>
      </section>
      <section className="tarjeta mb" aria-labelledby="t-pago">
        <h2 id="t-pago">Elige tu plan</h2>
        <p className="sec">Dos planes con precio en UF más IVA, mes a mes o con contrato anual. No pierdes nada de lo que cargaste.</p>
        {plan.enlace_agenda && (
          <p className="sec">
            ¿Dudas? <a href={plan.enlace_agenda} target="_blank" rel="noreferrer">Agenda una llamada con el fundador</a>.
          </p>
        )}
        {s && <p className="sin-margen">Elegiste el plan {NOMBRE_PLAN[s.plan_codigo] ?? s.plan_codigo}.</p>}
        {s?.estado === "solicitada" && (
          <p>
            Registramos tu solicitud. Falta <a href="/plan/agendar">agendar tu reunión de puesta en marcha</a>.
          </p>
        )}
        {s?.estado === "llamada_agendada" && (
          <p>
            Tu reunión de puesta en marcha con Abasto es el {fecha(s.fecha_llamada)}. <a href="/plan/agendar">Ver o cambiar la hora</a>.
          </p>
        )}
        {s?.estado === "integrando" && <p>Estamos configurando tu cuenta para el plan. Si ya no quieres seguir, escríbenos.</p>}
        {s && s.estado !== "integrando" && (
          <form action={retirar.bind(null, s.id, s.revision)}>
            <button className="btn sec2 peq" type="submit">
              Retirar la solicitud
            </button>
          </form>
        )}
        {plan.transferencia_pendiente && (
          <div className="aviso info" role="status">
            <p>
              Activamos tu plan {NOMBRE_PLAN[plan.transferencia_pendiente.plan_codigo] ?? plan.transferencia_pendiente.plan_codigo}. Falta que confirmemos tu transferencia
              (antes del {fecha(plan.transferencia_pendiente.transferencia_confirmar_antes_de)}).
            </p>
            {plan.transferencia_monto && (
              <p>
                Monto: <strong>{plan.transferencia_monto}</strong>. Referencia: <strong>{plan.transferencia_referencia}</strong>.
              </p>
            )}
            {plan.transferencia_datos && <p className="pre-linea">{plan.transferencia_datos}</p>}
            {plan.transferencia_comprobante && <p>Envía el comprobante a {plan.transferencia_comprobante}.</p>}
          </div>
        )}
        {plan.puede_pedir_pago && (
          <form className="form-grid" action={contratar} aria-label="Contratar un plan">
            {plan.cancelado_hasta && (
              <p className="sec">
                {plan.codigo_asignado === "corporativo"
                  ? `Puedes pedir el cambio ahora. Como tienes Corporativo pagado hasta el ${fecha(plan.cancelado_hasta)}, el plan nuevo puede partir desde el día siguiente, cuando terminemos la puesta en marcha.`
                  : `No tienes que esperar al ${fecha(plan.cancelado_hasta)} para cambiarte: sigues con tu plan mientras preparamos el nuevo y los días pagados que no uses se descuentan del primer pago. Si sobra algo, lo acordamos contigo.`}
              </p>
            )}
            <fieldset className="opciones-plan">
              <legend className="oculto-visual">Plan</legend>
              {plan.planes_elegibles.map((x) => {
                const precio = textoPrecio(plan.precios, x.codigo as CodigoPlan);
                return (
                  <label key={x.codigo} className="opcion-plan">
                    <span className="opcion-plan__cabeza">
                      <input type="radio" name="plan_codigo" value={x.codigo} required defaultChecked={x.codigo === porDefecto} />
                      <strong className="opcion-plan__nombre">{x.nombre}</strong>
                    </span>
                    <span className="opcion-plan__precio">{precio.precio}</span>
                    <span className="sec opcion-plan__detalle">{precio.detalle}</span>
                    <ul className="opcion-plan__lista">
                      {incluyeDe(x).map((linea) => (
                        <li key={linea}>{linea}</li>
                      ))}
                    </ul>
                  </label>
                );
              })}
            </fieldset>
            <fieldset className="opciones-plan opciones-pago">
              <legend>¿Cómo quieres pagar?</legend>
              <label>
                <input type="radio" name="periodicidad" value="mensual" defaultChecked /> Mes a mes
              </label>
              <label>
                <input type="radio" name="periodicidad" value="anual" /> Contrato anual (la puesta en marcha es gratis)
              </label>
            </fieldset>
            <div className="campo">
              <label htmlFor="cn">Nombre de contacto</label>
              <input id="cn" name="contacto_nombre" required minLength={2} maxLength={80} defaultValue={sesion?.nombre ?? ""} />
            </div>
            <div className="campo">
              <label htmlFor="cc">Correo de contacto</label>
              <input id="cc" name="contacto_correo" type="email" required defaultValue={sesion?.correo ?? ""} />
            </div>
            <div className="campo">
              <label htmlFor="ct">Teléfono (opcional)</label>
              <input id="ct" name="contacto_telefono" type="tel" maxLength={30} />
            </div>
            <div className="campo">
              <label htmlFor="cs">Sucursales que tendrías (opcional)</label>
              <input id="cs" name="sucursales_estimadas" type="number" min={1} />
            </div>
            <div className="campo">
              <label htmlFor="cno">Notas (opcional)</label>
              <textarea id="cno" name="notas_cliente" rows={2} maxLength={1000} />
            </div>
            <div>
              <button className="btn" type="submit">
                Contratar
              </button>
            </div>
          </form>
        )}
      </section>
      {plan.puede_cancelar && (
        <section className="tarjeta mb" aria-labelledby="t-cancelar">
          <h2 id="t-cancelar">Cancelar el plan</h2>
          <p className="sec">
            {plan.si_cancela_hasta && plan.si_cancela_vuelve_a ? (
              <>
                Puedes cancelar cuando quieras. Como todavía no confirmamos el pago de este plan, si cancelas hoy vuelves a{" "}
                {NOMBRE_PLAN[plan.si_cancela_vuelve_a] ?? plan.si_cancela_vuelve_a}, que tienes pagado hasta el{" "}
                <strong>{fecha(plan.si_cancela_hasta)}</strong>. Después tu empresa pasa al plan Gratis.
              </>
            ) : plan.si_cancela_hasta ? (
              <>
                Puedes cancelar cuando quieras. Si cancelas hoy, tu plan sigue activo hasta el <strong>{fecha(plan.si_cancela_hasta)}</strong> y no habrá
                cobros nuevos. Después tu empresa vuelve al plan Gratis.
              </>
            ) : (
              "Puedes cancelar cuando quieras. Si cancelas hoy, tu empresa vuelve al plan Gratis al instante."
            )}{" "}
            No se borra nada: tus productos, ventas, órdenes, sucursales y usuarios quedan guardados.{" "}
            {plan.si_cancela_hasta && !plan.si_cancela_vuelve_a
              ? "Hasta ese día puedes arrepentirte y seguir con tu plan; cuando termine, puedes volver a contratar."
              : "Puedes volver a contratar cuando quieras."}{" "}
            Lo que esté por pagar sigue pendiente.
          </p>
          {plan.transferencia_pendiente && (
            <p className="sec">
              ¿Ya transferiste? Escríbenos{plan.transferencia_comprobante && ` a ${plan.transferencia_comprobante}`} antes de cancelar: todavía no
              confirmamos tu pago.
            </p>
          )}
          <form className="form-grid" action={cancelarPlan} aria-label="Cancelar el plan">
            <div className="campo">
              <label htmlFor="mc">¿Por qué cancelas? (opcional)</label>
              <textarea id="mc" name="motivo" rows={2} maxLength={500} />
            </div>
            <label>
              <input type="checkbox" name="confirmo" value="si" required />{" "}
              {plan.si_cancela_hasta && plan.si_cancela_vuelve_a
                ? `Entiendo que vuelvo a ${NOMBRE_PLAN[plan.si_cancela_vuelve_a] ?? plan.si_cancela_vuelve_a} hasta el ${fecha(plan.si_cancela_hasta)}`
                : plan.si_cancela_hasta
                ? `Entiendo que mi plan termina el ${fecha(plan.si_cancela_hasta)} y vuelvo a Gratis` : "Entiendo que vuelvo al plan Gratis"}
            </label>
            <div>
              <button className="btn sec2" type="submit">
                Cancelar mi plan
              </button>
            </div>
          </form>
        </section>
      )}
      <section className="tarjeta" aria-labelledby="t-sop">
        <h2 id="t-sop">Acceso de soporte</h2>
        <p className="sec">El equipo de Abasto solo ve tus datos si tú lo autorizas. Todo lo que revise queda registrado y puedes cortarlo cuando quieras.</p>
        {accesos.length === 0 && <p className="sec sin-margen">Nadie ha pedido acceso.</p>}
        {accesos.map((x) => (
          <div key={x.id} className="ficha-solicitud">
            <p className="sin-margen">
              <strong>{ESTADO_ACCESO[x.estado] ?? x.estado}</strong>: {x.motivo}
            </p>
            <ul className="meta">
              <li>{ALCANCE[x.alcance]}</li>
              <li>Pedido el {fechaHora(x.creado_en)}</li>
              {x.vence_en && <li>Vence el {fechaHora(x.vence_en)}</li>}
              <li>Revisó {x.lecturas} pantallas</li>
            </ul>
            {x.estado === "solicitado" && (
              <>
                <form action={decidir.bind(null, x.id, x.revision, "autorizar")}>
                  <div className="campo">
                    <label htmlFor={`al-${x.id}`}>Alcance</label>
                    <select id={`al-${x.id}`} name="alcance" defaultValue={x.alcance}>
                      <option value="lectura">Solo ver</option>
                      {x.alcance === "lectura_escritura" && <option value="lectura_escritura">Ver y cambiar</option>}
                    </select>
                  </div>
                  <button className="btn peq" type="submit">
                    Autorizar
                  </button>
                </form>
                <form action={decidir.bind(null, x.id, x.revision, "rechazar")}>
                  <button className="btn sec2 peq" type="submit">
                    Rechazar
                  </button>
                </form>
              </>
            )}
            {x.vigente && (
              <form action={decidir.bind(null, x.id, x.revision, "revocar")}>
                <button className="btn sec2 peq" type="submit">
                  Cortar el acceso
                </button>
              </form>
            )}
          </div>
        ))}
      </section>
    </>
  );
}
