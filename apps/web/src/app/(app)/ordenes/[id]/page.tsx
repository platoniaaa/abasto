import { randomUUID } from "node:crypto";

import { ChevronLeft } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { type ColumnaTabla, Tabla } from "../../../../componentes/Tabla";
import { MOTIVOS_ANULACION, cuerpoAnulacion, opcionesDeAnulacion } from "../../../../lib/anular";
import { llamarApi } from "../../../../lib/api";
import { avisoCorreoOc } from "../../../../lib/correo_oc";
import { clp, num } from "../../../../lib/flujo";
import {
  BOTON_NO_LLEGO,
  BOTON_PARCIAL,
  ENLACE_SEGUIMIENTO,
  ETIQUETA_LLEGO_EL,
  RUTA_SEGUIMIENTO,
  type PreguntaRecepcion,
  type RespuestaRecepcion,
  botonConfirmar,
  hoySantiago,
  mananaSantiago,
  textoAlertaFija,
} from "../../../../lib/recepcion";
import { planIncluye, puedo } from "../../../../lib/rol";
import { ChipEstado } from "../estado";

type Detalle = {
  orden: {
    id: string;
    revision: number;
    numero: number;
    estado: string;
    estado_texto: string;
    proveedor: string;
    sucursal: string;
    monto_total_clp: number;
    fecha_envio: string | null;
    aprobada_por: string | null;
    aprobada_en: string | null;
    motivo_rechazo: string | null;
    medio_envio: string | null;
    motivo_cierre_texto: string | null;
    canal_pedido: "correo" | "whatsapp" | "portal";
    portal_url: string | null;
    estado_proveedor: "confirmada" | "en_camino" | null;
    proveedor_fecha_entrega: string | null;
    portal_cargada_en: string | null;
    correo_pedidos: string | null;
    correo_estado: string | null;
    proveedor_despachada_en: string | null;
  };
  detalle: {
    id: string;
    revision: number;
    codigo: string;
    descripcion: string;
    cantidad: number;
    costo_unitario_clp: number;
    monto_linea_clp: number;
    cantidad_sugerida: number | null;
    motivo_cambio: string | null;
    cantidad_recibida: number;
    cantidad_cancelada: number;
    saldo: number;
  }[];
  recepciones: { id: string; fecha_recepcion: string; numero_documento: string | null; registrada_por: string | null; unidades: number }[];
};

const MEDIOS: Record<string, string> = { pdf: "PDF", excel: "Excel", correo: "correo", externo: "otro medio", whatsapp: "WhatsApp", portal: "el portal del proveedor" };
const EDITABLES = new Set(["borrador", "aprobada"]);
const ABIERTAS = new Set(["enviada", "recepcion_parcial"]);

const fechaCl = (iso: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("-") : "—");

export const metadata: Metadata = { title: "Orden de compra" };

type Linea = Detalle["detalle"][number];

/** Las líneas cuando no se editan: tabla en escritorio y tarjetas en el celular, con el producto nombrando cada una. */
function columnasLineas(enviada: boolean): ColumnaTabla<Linea>[] {
  const columnas: ColumnaTabla<Linea>[] = [
    {
      clave: "producto",
      titulo: "Producto",
      celda: (l) => (
        <>
          {l.descripcion || l.codigo}
          {l.descripcion && <span className="sec cod">{l.codigo}</span>}
        </>
      ),
      encabezadoFila: true,
    },
    { clave: "cantidad", titulo: "Cantidad", celda: (l) => num(l.cantidad), numerica: true },
    { clave: "costo", titulo: "Costo", celda: (l) => clp(l.costo_unitario_clp), numerica: true },
    { clave: "total", titulo: "Total", celda: (l) => clp(l.monto_linea_clp), numerica: true },
  ];
  if (enviada) {
    columnas.push(
      {
        clave: "recibido",
        titulo: "Recibido",
        celda: (l) => (
          <>
            {num(l.cantidad_recibida)}
            {l.cantidad_cancelada > 0 && <span className="sec">cancelado {num(l.cantidad_cancelada)}</span>}
          </>
        ),
        numerica: true,
      },
      { clave: "saldo", titulo: "En camino", celda: (l) => num(l.saldo), numerica: true },
    );
  }
  columnas.push({
    clave: "cambio",
    titulo: "Cambio",
    celda: (l) => (l.motivo_cambio ? `${l.motivo_cambio} (sugerido: ${num(l.cantidad_sugerida)})` : <span className="sin-dato">Lo sugerido</span>),
  });
  return columnas;
}

type Resultado = { ok: true } | { ok: false; error: { mensaje: string; campos?: { mensaje: string }[] } };

function volver(id: string, r: Resultado, ok?: string): never {
  if (!r.ok) redirect(`/ordenes/${id}?error=${encodeURIComponent(r.error.campos?.[0]?.mensaje ?? r.error.mensaje)}`);
  redirect(`/ordenes/${id}${ok ? `?ok=${encodeURIComponent(ok)}` : ""}`);
}

async function transicion(id: string, accion: string, ok: string, datos?: FormData) {
  "use server";
  const motivo = datos ? String(datos.get("motivo") ?? "").trim() : "";
  const medio = datos ? String(datos.get("medio_envio") ?? "") : "";
  const cuerpo = motivo ? { motivo } : medio ? { medio_envio: medio } : undefined;
  volver(id, await llamarApi(`/api/v1/ordenes/${id}/${accion}`, { metodo: "POST", cuerpo }), ok);
}

async function enviarAlProveedor(id: string) {
  "use server";
  const r = await llamarApi<{ mensaje: string }>(`/api/v1/ordenes/${id}/enviar_correo`, { metodo: "POST" });
  volver(id, r, r.ok ? r.datos.mensaje : undefined);
}

async function cambiarLinea(id: string, linea: string, revision: number, datos: FormData) {
  "use server";
  const motivo = String(datos.get("motivo") ?? "").trim();
  const cuerpo = { cantidad: String(datos.get("cantidad") ?? "0"), motivo: motivo || null };
  volver(id, await llamarApi(`/api/v1/ordenes/${id}/lineas/${linea}`, { metodo: "PATCH", cuerpo, revision }), "Guardé la línea.");
}

async function quitarLinea(id: string, linea: string, revision: number) {
  "use server";
  volver(id, await llamarApi(`/api/v1/ordenes/${id}/lineas/${linea}`, { metodo: "DELETE", revision }), "Quité la línea.");
}

async function recibir(id: string, revision: number, lineas: string[], datos: FormData) {
  "use server";
  const cuerpo = {
    orden_compra_id: id,
    fecha_recepcion: String(datos.get("fecha_recepcion") ?? hoySantiago()),
    numero_documento: String(datos.get("numero_documento") ?? "").trim() || null,
    lineas: lineas.map((linea) => ({ linea_id: linea, cantidad: String(datos.get(`recibido_${linea}`) || "0") })),
  };
  const r = await llamarApi<{ estado_texto: string }>("/api/v1/recepciones", { metodo: "POST", cuerpo, revision, idempotencia: randomUUID() });
  volver(id, r, r.ok ? `Recepción registrada. La OC queda: ${r.datos.estado_texto}.` : undefined);
}

/** La respuesta a «¿Llegó el pedido?» (04 RF-COM-035). Con «Llegó parcial» van solo las líneas con cantidad escrita; con «No ha
 * llegado», la fecha nueva si la persona la puso. La API registra la recepción con su servicio de siempre. */
async function responderPregunta(id: string, revision: number, respuesta: "completo" | "parcial" | "no_llego", lineas: string[], datos: FormData) {
  "use server";
  const cuerpo: Record<string, unknown> = { respuesta, canal: "panel" };
  if (respuesta === "completo") cuerpo.fecha_recepcion = String(datos.get("fecha_completo") || hoySantiago());
  if (respuesta === "parcial") {
    cuerpo.fecha_recepcion = String(datos.get("fecha_parcial") || hoySantiago());
    cuerpo.lineas = lineas.flatMap((linea) => {
      const cantidad = String(datos.get(`parcial_${linea}`) ?? "").trim();
      return cantidad ? [{ linea_id: linea, cantidad }] : [];
    });
  }
  const fechaNueva = respuesta === "no_llego" ? String(datos.get("fecha_nueva") ?? "").trim() : "";
  if (fechaNueva) cuerpo.fecha_nueva = fechaNueva;
  const r = await llamarApi<RespuestaRecepcion>(`/api/v1/ordenes/${id}/pregunta-recepcion`, { metodo: "POST", cuerpo, revision, idempotencia: randomUUID() });
  if (!r.ok) volver(id, r);
  redirect(`/ordenes/${id}?ok=${encodeURIComponent(r.datos.mensaje)}${r.datos.seguimiento_disponible ? "&seguimiento=1" : ""}`);
}

async function anular(id: string, revision: number, datos: FormData) {
  "use server";
  const cuerpo = cuerpoAnulacion(datos);
  const r = await llamarApi(`/api/v1/ordenes/${id}/anular`, { metodo: "POST", cuerpo, revision, idempotencia: randomUUID() });
  const ok = cuerpo.avisar_proveedor
    ? "Anulaste la OC y le estoy avisando al proveedor por correo. Ya no cuenta como en camino: recalcula para verlo en la sugerencia."
    : "Anulaste la OC. No le avisé al proveedor. Ya no cuenta como en camino: recalcula para verlo en la sugerencia.";
  volver(id, r, ok);
}

export default async function Orden({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ error?: string; ok?: string; seguimiento?: string }> }) {
  const { id } = await params;
  const { error, ok, seguimiento } = await searchParams;
  const [r, puedeEditar, puedeAprobar, puedeEnviar, puedeRecibir, enviaPorTi] = await Promise.all([
    llamarApi<Detalle>(`/api/v1/ordenes/${id}`),
    puedo("ordenes_compra.editar"),
    puedo("ordenes_compra.aprobar"),
    puedo("ordenes_compra.enviar"),
    puedo("recepciones.registrar"),
    planIncluye("envio_pedidos_proveedor"),
  ]);
  if (!r.ok) {
    if (r.estado === 404 || r.estado === 422) notFound();
    return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  }
  const { orden, detalle, recepciones } = r.datos;
  const estado = orden.estado;
  const editable = puedeEditar && EDITABLES.has(estado);
  const enviada = !["borrador", "por_aprobar", "aprobada"].includes(estado);
  const abierta = ABIERTAS.has(estado);
  const conSaldo = detalle.filter((l) => l.saldo > 0);
  // «¿Llegó el pedido?»: solo en una OC en camino, para quien puede registrar recepciones (04 RF-COM-035).
  const rPregunta = abierta && puedeRecibir ? await llamarApi<{ preguntas: PreguntaRecepcion[] }>(`/api/v1/recepciones/preguntas?orden_id=${id}`) : null;
  const pregunta = rPregunta?.ok ? rPregunta.datos.preguntas[0] : undefined;
  // La columna «Cambio» solo cuando alguna línea se apartó de lo sugerido: vacía no dice nada.
  const hayCambios = detalle.some((l) => l.motivo_cambio);
  const rebote = avisoCorreoOc(estado, orden.correo_estado);
  const anulacion = opcionesDeAnulacion({
    estado,
    conRecepciones: recepciones.length > 0,
    despachada: orden.proveedor_despachada_en !== null,
    esAdministrador: puedeAprobar,
    puedeEditar,
    conCorreo: orden.correo_pedidos !== null,
  });
  return (
    <>
      <Link className="volver" href="/ordenes">
        <ChevronLeft size={20} strokeWidth={1.75} aria-hidden="true" />
        Órdenes de compra
      </Link>
      <div className="encabezado">
        <div>
          <div className="titulo-estado">
            <h1>Orden de compra N° {orden.numero}</h1>
            <ChipEstado estado={estado} texto={orden.estado_texto} />
          </div>
          <ul className="meta">
            <li>
              <strong>{orden.proveedor}</strong>
            </li>
            <li>{orden.sucursal}</li>
            {orden.aprobada_por && <li>Aprobada por {orden.aprobada_por}</li>}
            {orden.fecha_envio && (
              <li>
                Enviada el {fechaCl(orden.fecha_envio)}
                {orden.medio_envio ? ` por ${MEDIOS[orden.medio_envio] ?? orden.medio_envio}` : ""}
              </li>
            )}
          </ul>
        </div>
        <div className="der">
          {estado !== "borrador" && estado !== "por_aprobar" && (
            <>
              <a className="btn sec2" href={`/flujo/archivo/ordenes/${id}/excel`}>Descargar Excel</a>
              <a className="btn sec2" href={`/flujo/archivo/ordenes/${id}/pdf`}>Descargar PDF</a>
            </>
          )}
          {estado === "borrador" && puedeEditar && (
            <form action={transicion.bind(null, id, "pedir_aprobacion", "La OC quedó esperando aprobación.")}>
              <button className={puedeAprobar ? "btn sec2" : "btn"} type="submit">Pedir aprobación</button>
            </form>
          )}
          {(estado === "borrador" || estado === "por_aprobar") && puedeAprobar && (
            <form action={transicion.bind(null, id, "aprobar", "Aprobaste la OC.")}>
              <button className="btn" type="submit">Aprobar</button>
            </form>
          )}
          {estado === "por_aprobar" && puedeEditar && (
            <form action={transicion.bind(null, id, "retirar", "Retiraste la solicitud: la OC volvió a borrador.")}>
              <button className="btn fantasma" type="submit">Retirar</button>
            </form>
          )}
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && (
        <div className="aviso exito" role="status">
          <p>
            {ok}
            {seguimiento === "1" && (
              <>
                {" "}
                <Link href={RUTA_SEGUIMIENTO}>{ENLACE_SEGUIMIENTO}</Link>
              </>
            )}
          </p>
        </div>
      )}
      {rebote && (
        <div className="aviso alerta" role="status">
          <p>
            <strong>{rebote.etiqueta}.</strong> {rebote.texto}
          </p>
        </div>
      )}
      {estado === "anulada" && (
        <div className="aviso info" role="status"><p>Anulada{orden.motivo_cierre_texto ?? orden.motivo_rechazo ? `: ${orden.motivo_cierre_texto ?? orden.motivo_rechazo}` : "."}</p></div>
      )}
      {orden.motivo_rechazo && estado === "borrador" && (
        <div className="aviso alerta" role="status"><p>Volvió a borrador: {orden.motivo_rechazo}</p></div>
      )}
      {estado === "aprobada" && puedeEditar && (
        <div className="aviso info" role="status"><p>Si cambias esta OC, vuelve a borrador y hay que aprobarla de nuevo.</p></div>
      )}
      {orden.estado_proveedor && (
        <div className="aviso exito" role="status">
          <p>
            {orden.estado_proveedor === "en_camino"
              ? `En camino: ${orden.proveedor} la despachó${orden.proveedor_fecha_entrega ? ` y la entrega el ${fechaCl(orden.proveedor_fecha_entrega)}` : ""}.`
              : `Confirmada por ${orden.proveedor}: entrega el ${fechaCl(orden.proveedor_fecha_entrega)}.`}
          </p>
        </div>
      )}
      {estado === "aprobada" && orden.canal_pedido === "portal" && (
        <section className="tarjeta mb" aria-labelledby="t-portal">
          <h2 id="t-portal">Carga este pedido en el portal de {orden.proveedor}</h2>
          <p className="sec">Te dejé el pedido listo para subirlo. Abasto no entra al portal: lo cargas tú y me avisas.</p>
          <div className="acciones">
            {orden.portal_url && (
              <a className="btn sec2" href={orden.portal_url} target="_blank" rel="noopener noreferrer">Abrir el portal</a>
            )}
            <a className="btn sec2" href={`/flujo/archivo/ordenes/${id}/excel`}>Excel para el portal</a>
            <a className="btn sec2" href={`/flujo/archivo/ordenes/${id}/csv`}>CSV para el portal</a>
            {puedeEnviar && (
              <form action={transicion.bind(null, id, "portal_cargado", "Anoté que la cargaste en el portal: la OC quedó enviada.")}>
                <button className="btn" type="submit">Ya lo cargué</button>
              </form>
            )}
          </div>
        </section>
      )}
      {estado === "aprobada" && orden.canal_pedido !== "portal" && puedeEnviar && !enviaPorTi && (
        <div className="aviso info" role="status">
          <p>
            Con Premium, Abasto envía la orden a tu proveedor. En tu plan, descárgala en PDF o Excel, mándasela y márcala como enviada.{" "}
            <Link href="/plan">Ver planes</Link>
          </p>
        </div>
      )}
      {estado === "aprobada" && orden.canal_pedido !== "portal" && puedeEnviar && enviaPorTi && (
        <form className="mb" action={enviarAlProveedor.bind(null, id)}>
          <button className="btn" type="submit">Enviar al proveedor por {orden.canal_pedido === "whatsapp" ? "WhatsApp" : "correo"}</button>
        </form>
      )}
      {estado === "por_aprobar" && !puedeAprobar && (
        <div className="aviso info" role="status"><p>La OC espera que un Administrador la apruebe. Mientras tanto no se puede cambiar.</p></div>
      )}
      {estado === "por_aprobar" && puedeAprobar && (
        <form className="tarjeta filtros mb" action={transicion.bind(null, id, "rechazar", "Rechazaste la OC: volvió a borrador.")}>
          <div className="campo">
            <label htmlFor="motivo-rechazo">Rechazar con motivo</label>
            <input id="motivo-rechazo" name="motivo" type="text" required minLength={3} maxLength={300} />
          </div>
          <button className="btn sec2" type="submit">Rechazar</button>
        </form>
      )}
      {estado === "aprobada" && puedeEnviar && (
        <form className="tarjeta filtros mb" action={transicion.bind(null, id, "marcar_enviada", "La OC quedó enviada: su saldo cuenta como en camino.")}>
          <div className="campo">
            <label htmlFor="medio">¿Cómo se la mandaste al proveedor?</label>
            <select id="medio" name="medio_envio" defaultValue="pdf">
              <option value="pdf">PDF</option>
              <option value="excel">Excel</option>
              <option value="externo">Por otro medio</option>
            </select>
          </div>
          <button className="btn" type="submit">Marcar como enviada</button>
        </form>
      )}
      {pregunta && (
        <section className="tarjeta destacada mb" id="pregunta-recepcion" aria-labelledby="t-pregunta">
          <h2 id="t-pregunta">{pregunta.texto}</h2>
          {pregunta.alerta_fija && (
            <div className="aviso alerta" role="status">
              <p>{textoAlertaFija(pregunta.dias_sin_confirmar)}</p>
            </div>
          )}
          <form action={responderPregunta.bind(null, id, pregunta.revision, "completo", [])}>
            <div className="campo">
              <label htmlFor="fecha_completo">{ETIQUETA_LLEGO_EL}</label>
              <input id="fecha_completo" name="fecha_completo" type="date" required defaultValue={hoySantiago()} max={hoySantiago()} min={orden.fecha_envio ?? undefined} />
            </div>
            <button className="btn mt" type="submit">{botonConfirmar(pregunta.tipo)}</button>
          </form>
          <details className="mt">
            <summary>{BOTON_PARCIAL}</summary>
            <form action={responderPregunta.bind(null, id, pregunta.revision, "parcial", pregunta.lineas.map((l) => l.linea_id))}>
              <div className="form-grid">
                <div className="campo">
                  <label htmlFor="fecha_parcial">Fecha de recepción</label>
                  <input id="fecha_parcial" name="fecha_parcial" type="date" required defaultValue={hoySantiago()} max={hoySantiago()} min={orden.fecha_envio ?? undefined} />
                </div>
                {pregunta.lineas.map((l) => (
                  <div className="campo" key={l.linea_id}>
                    <label htmlFor={`parcial_${l.linea_id}`}>{l.codigo} {l.descripcion}: llegaron</label>
                    <input id={`parcial_${l.linea_id}`} name={`parcial_${l.linea_id}`} type="number" min={0} step="any" aria-describedby={`faltaban_${l.linea_id}`} />
                    <p className="sec sin-margen" id={`faltaban_${l.linea_id}`}>Faltaban {num(l.saldo)} {l.unidad}</p>
                  </div>
                ))}
              </div>
              <button className="btn sec2 mt" type="submit">Guardar lo que llegó</button>
            </form>
          </details>
          <details className="mt">
            <summary>{BOTON_NO_LLEGO}</summary>
            <form action={responderPregunta.bind(null, id, pregunta.revision, "no_llego", [])}>
              <div className="campo">
                <label htmlFor="fecha_nueva">¿Cuándo crees que llega? (opcional)</label>
                <input id="fecha_nueva" name="fecha_nueva" type="date" min={mananaSantiago()} />
              </div>
              <button className="btn sec2 mt" type="submit">Guardar</button>
            </form>
          </details>
        </section>
      )}
      {editable ? (
        <div className="tabla-cont tabla-apilable" role="region" aria-label="Líneas de la orden" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th scope="col">Código</th>
                <th scope="col">Descripción</th>
                <th scope="col" className="num">Costo</th>
                <th scope="col" className="num">Total</th>
                {enviada && <th scope="col" className="num">Recibido</th>}
                {enviada && <th scope="col" className="num">En camino</th>}
                {hayCambios && <th scope="col">Cambio</th>}
                <th scope="col">Cantidad y motivo</th>
              </tr>
            </thead>
            <tbody>
              {detalle.map((l) => (
                <tr key={l.id}>
                  <td className="cod" data-etq="Código">{l.codigo}</td>
                  <td className="apilable-nombre">{l.descripcion}</td>
                  <td className="num" data-etq="Costo">{clp(l.costo_unitario_clp)}</td>
                  <td className="num" data-etq="Total">{clp(l.monto_linea_clp)}</td>
                  {enviada && (
                    <td className="num" data-etq="Recibido">
                      {num(l.cantidad_recibida)}
                      {l.cantidad_cancelada > 0 && <div className="sec">cancelado {num(l.cantidad_cancelada)}</div>}
                    </td>
                  )}
                  {enviada && <td className="num" data-etq="En camino">{num(l.saldo)}</td>}
                  {hayCambios && (
                    <td className={l.motivo_cambio ? undefined : "apilable-vacia"} data-etq="Cambio">
                      {l.motivo_cambio ? `${l.motivo_cambio} (sugerido: ${num(l.cantidad_sugerida)})` : ""}
                    </td>
                  )}
                  <td className="apilable-editar">
                    {/* Una sola cantidad (la que se edita). En el celular los rótulos se ven; en escritorio los da la cabecera. */}
                    <form className="acciones-fila" action={cambiarLinea.bind(null, id, l.id, l.revision)}>
                      <span className="campo-linea">
                        <label className="rotulo-movil" htmlFor={`cant-${l.id}`}>
                          Cantidad<span className="oculto-visual"> de {l.codigo}</span>
                        </label>
                        <input id={`cant-${l.id}`} name="cantidad" type="number" min={0} step="any" defaultValue={l.cantidad} />
                      </span>
                      <span className="campo-linea campo-linea--ancho">
                        <label className="rotulo-movil" htmlFor={`mot-${l.id}`}>
                          Motivo del cambio<span className="oculto-visual"> de {l.codigo}</span>
                        </label>
                        <input id={`mot-${l.id}`} name="motivo" type="text" maxLength={300} placeholder="Motivo del cambio" defaultValue={l.motivo_cambio ?? ""} />
                      </span>
                      <button className="btn sec2 peq" type="submit">Guardar</button>
                    </form>
                    <form action={quitarLinea.bind(null, id, l.id, l.revision)}>
                      <button className="btn fantasma peq" type="submit">Quitar</button>
                    </form>
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td colSpan={3}>Total sin IVA</td>
                <td className="num">{clp(orden.monto_total_clp)}</td>
                <td className="apilable-vacia" colSpan={(enviada ? 2 : 0) + (hayCambios ? 1 : 0) + 1} />
              </tr>
            </tfoot>
          </table>
        </div>
      ) : (
        <>
          <Tabla titulo="Lo que pides" columnas={columnasLineas(enviada)} filas={detalle} clave={(l) => l.id} vacio="La orden no tiene productos." tarjetas />
          <p className="total-orden">
            <span className="etq">Total sin IVA</span>
            <span className="cifra">{clp(orden.monto_total_clp)}</span>
          </p>
        </>
      )}
      {abierta && puedeRecibir && (
        <section className="tarjeta mt" aria-labelledby="t-rec">
          <h2 id="t-rec">Registrar recepción</h2>
          <p className="sec">Anota cuánto llegó de cada producto. Por defecto, lo que falta por llegar.</p>
          <form action={recibir.bind(null, id, orden.revision, conSaldo.map((l) => l.id))}>
            <div className="form-grid">
              <div className="campo">
                <label htmlFor="fecha_recepcion">Fecha de recepción</label>
                <input id="fecha_recepcion" name="fecha_recepcion" type="date" required defaultValue={hoySantiago()} max={hoySantiago()} min={orden.fecha_envio ?? undefined} />
              </div>
              <div className="campo">
                <label htmlFor="numero_documento">Guía o factura (opcional)</label>
                <input id="numero_documento" name="numero_documento" type="text" maxLength={60} />
              </div>
              {conSaldo.map((l) => (
                <div className="campo" key={l.id}>
                  <label htmlFor={`recibido_${l.id}`}>{l.descripcion || l.codigo} (faltan {num(l.saldo)} u)</label>
                  <input id={`recibido_${l.id}`} name={`recibido_${l.id}`} type="number" min={0} step="any" defaultValue={l.saldo} />
                </div>
              ))}
            </div>
            <button className="btn mt" type="submit">Guardar recepción</button>
          </form>
          {puedeEditar && (
            <form className="filtros mt" action={transicion.bind(null, id, "cerrar_con_faltante", "Cerraste la OC: lo que faltaba dejó de contar como en camino.")}>
              <div className="campo">
                <label htmlFor="motivo-cierre">¿Dejas de esperar lo que falta? Motivo</label>
                <input id="motivo-cierre" name="motivo" type="text" required minLength={3} maxLength={300} />
              </div>
              <button className="btn fantasma" type="submit">Cerrar con faltante</button>
            </form>
          )}
        </section>
      )}
      {recepciones.length > 0 && (
        <section className="tarjeta mt" aria-labelledby="t-hist">
          <h2 id="t-hist">Recepciones</h2>
          <ul className="lista-limpia">
            {recepciones.map((x) => (
              <li className="fila-dato" key={x.id}>
                <ul className="meta">
                  <li>
                    <strong>{fechaCl(x.fecha_recepcion)}</strong>
                  </li>
                  {x.numero_documento && <li>Documento {x.numero_documento}</li>}
                  {x.registrada_por && <li>{x.registrada_por}</li>}
                </ul>
                <span>{num(x.unidades)} u</span>
              </li>
            ))}
          </ul>
          {orden.motivo_cierre_texto && estado === "cerrada_con_faltante" && <p className="sec">Cerrada con faltante: {orden.motivo_cierre_texto}</p>}
        </section>
      )}
      {anulacion.mostrar && (
        // Cerrado: lo destructivo no compite con «Aprobar». Se abre a propósito.
        <details className="tarjeta mt anular-oc">
          <summary>
            <h2 id="t-anular">Anular esta OC</h2>
          </summary>
          {anulacion.advertenciaEnviada ? (
            <p className="sec">Usa esto solo si el proveedor no tomará esta OC. Si ya llegó algo, registra la recepción.</p>
          ) : (
            <p className="sec">La OC queda anulada con su número y deja de marcar sus productos como pedidos.</p>
          )}
          <form action={anular.bind(null, id, orden.revision)}>
            <div className="form-grid">
              <div className="campo">
                <label htmlFor="motivo-anular">Motivo</label>
                <select id="motivo-anular" name="motivo" required defaultValue="">
                  <option value="" disabled>Elige un motivo</option>
                  {MOTIVOS_ANULACION.map((m) => (
                    <option key={m.codigo} value={m.codigo}>{m.texto}</option>
                  ))}
                </select>
              </div>
              <div className="campo">
                <label htmlFor="motivo-texto-anular">Detalle (obligatorio si eliges «Otro»)</label>
                <input id="motivo-texto-anular" name="motivo_texto" type="text" maxLength={300} />
              </div>
            </div>
            {anulacion.ofrecerAviso && (
              <div className="campo mt">
                <label>
                  <input type="checkbox" name="avisar_proveedor" value="si" disabled={!anulacion.avisoHabilitado} />{" "}
                  Avisar a {orden.proveedor} por correo que la OC quedó anulada
                </label>
                <p className="sec sin-margen">
                  {anulacion.avisoHabilitado
                    ? `Solo si lo marcas: le llega a ${orden.correo_pedidos} un correo con el número de la OC, sin el motivo.`
                    : "Este proveedor no tiene correo de pedidos: avísale tú o completa su correo en Proveedores."}
                </p>
              </div>
            )}
            <button className="btn peligro mt" type="submit">Anular la OC</button>
          </form>
        </details>
      )}
    </>
  );
}
