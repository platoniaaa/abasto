import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { avisoCorreoOc } from "../../../lib/correo_oc";
import { clp, num } from "../../../lib/flujo";
import { textoBotonAprobar } from "../../../lib/planes";
import { planIncluye, puedo } from "../../../lib/rol";

import { ajustarLinea, aprobar, enviarCorreo, enviarSeguimiento, guardarCorreo, rechazar, revisarAhora } from "./acciones";
import { ConfigAprobacionAbastin } from "./ConfigAprobacion";
import { EquipoWhatsapp } from "./EquipoWhatsapp";
import { LineaPremium } from "./LineaPremium";
import { MisCanales } from "./MisCanales";
import { type Actividad, type Bandeja, type Propuesta, type Seguimiento, esperaAprobacion, fechaCl, fechaHoraCl } from "./tipos";

export const metadata: Metadata = { title: "Órdenes por aprobar" };

const ESTADOS: Record<string, string> = {
  borrador: "Esperando tu aprobación",
  por_aprobar: "Por aprobar",
  aprobada: "Aprobada, sin enviar",
  enviada: "Enviada",
  recepcion_parcial: "Recepción parcial",
  cerrada: "Cerrada",
  cerrada_con_faltante: "Cerrada con faltante",
  anulada: "Descartada",
};

type Permisos = { editar: boolean; aprobar: boolean; enviar: boolean; proveedores: boolean; enviaPedidos: boolean };

function CorreoProveedor({ p, permisos }: { p: Propuesta; permisos: Permisos }) {
  if (!permisos.proveedores) {
    return (
      <div className="aviso alerta" role="status">
        <p>{p.proveedor} no tiene correo de pedidos. Pídele a un Administrador que lo registre.</p>
      </div>
    );
  }
  return (
    <form className="tarjeta filtros mb" action={guardarCorreo.bind(null, p.proveedor_id, "/abastin")}>
      <div className="campo">
        <label htmlFor={`correo-${p.id}`}>Correo de pedidos de {p.proveedor}</label>
        <input id={`correo-${p.id}`} name="correo_pedidos" type="email" required maxLength={254} placeholder="pedidos@proveedor.cl" defaultValue={p.correo_pedidos ?? ""} />
      </div>
      <button className="btn sec2" type="submit">Guardar correo</button>
    </form>
  );
}

function Linea({ p, l, editable }: { p: Propuesta; l: Propuesta["lineas"][number]; editable: boolean }) {
  const ajustada = l.cantidad_sugerida !== null && l.cantidad !== l.cantidad_sugerida;
  return (
    <tr>
      <td className="cod">{l.codigo}</td>
      <td>
        {l.descripcion}
        {l.riesgo_de_quiebre && <span className="chip rojo peq-chip"> Riesgo de quiebre</span>}
        <details className="ayuda">
          <summary>¿Por qué esta cantidad?</summary>
          {l.motivo_texto && <p>{l.motivo_texto}</p>}
          <ol className="pasos">
            {l.explicacion.map((paso, i) => (
              <li key={i}>{paso}</li>
            ))}
          </ol>
        </details>
      </td>
      <td className="num">
        {num(l.cantidad)}
        {ajustada && <div className="sec">el motor sugirió {num(l.cantidad_sugerida)}</div>}
      </td>
      <td className="num">{clp(l.monto_linea_clp)}</td>
      <td>
        {ajustada && l.motivo_cambio && <div className="sec">Ajuste: {l.motivo_cambio}</div>}
        {editable && (
          <form className="acciones-fila" action={ajustarLinea.bind(null, p.id, l.id, l.revision)}>
            <label className="oculto-visual" htmlFor={`cant-${l.id}`}>Cantidad de {l.codigo}</label>
            <input id={`cant-${l.id}`} name="cantidad" type="number" min={0} step="any" defaultValue={l.cantidad} />
            <label className="oculto-visual" htmlFor={`mot-${l.id}`}>Motivo del ajuste de {l.codigo}</label>
            <input id={`mot-${l.id}`} name="motivo" type="text" maxLength={300} placeholder="Motivo del ajuste" defaultValue={l.motivo_cambio ?? ""} />
            <button className="btn sec2 peq" type="submit">Ajustar</button>
          </form>
        )}
      </td>
    </tr>
  );
}

function TarjetaPropuesta({ p, permisos, premium = false }: { p: Propuesta; permisos: Permisos; premium?: boolean }) {
  const espera = esperaAprobacion(p);
  const rebote = avisoCorreoOc(p.estado, p.correo_estado);
  const editable = permisos.editar && p.estado === "borrador";
  return (
    <section className="tarjeta mb propuesta" aria-labelledby={`oc-${p.id}`}>
      <div className="encabezado">
        <div>
          <h3 id={`oc-${p.id}`}>
            OC N° {p.numero} a {p.proveedor}
          </h3>
          <p className="sec sin-margen">
            {p.sucursal}. {p.lineas.length} {p.lineas.length === 1 ? "producto" : "productos"}, total neto <strong>{clp(p.monto_total_clp)}</strong>.
          </p>
          <p className="sec sin-margen">
            {p.canal_pedido === "portal"
              ? "Se carga en el portal del proveedor"
              : p.canal_pedido === "whatsapp"
                ? "Se envía por WhatsApp"
                : p.correo_pedidos
                  ? `Se envía a ${p.correo_pedidos}`
                  : "Sin correo de pedidos"}
          </p>
        </div>
        <span className={`chip ${espera ? "neutro" : "amarillo"}`}>{ESTADOS[p.estado]}</span>
      </div>
      {p.estado === "aprobada" && p.correo_estado === "pendiente" && <Aviso variante="info">La estoy enviando al proveedor…</Aviso>}
      {rebote && <Aviso variante="atencion">{rebote.etiqueta}. {rebote.texto}</Aviso>}
      {p.estado === "aprobada" && p.correo_estado === "fallido" && <Aviso variante="error">No pude enviar el correo. La OC sigue aprobada: intenta de nuevo o envíala por otro medio.</Aviso>}
      {p.estado === "aprobada" && p.canal_pedido === "portal" && (
        <Aviso variante="atencion">Carga este pedido en el portal de {p.proveedor}. En la OC están el Excel, el CSV y el botón «Ya lo cargué».</Aviso>
      )}
      {p.canal_pedido === "correo" && !p.correo_pedidos && <CorreoProveedor p={p} permisos={permisos} />}
      <div className="tabla-cont" role="region" aria-label={`Líneas de la OC N° ${p.numero}`} tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Código</th>
              <th scope="col">Producto</th>
              <th scope="col" className="num">Cantidad</th>
              <th scope="col" className="num">Total</th>
              <th scope="col">Ajuste</th>
            </tr>
          </thead>
          <tbody>
            {p.lineas.map((l) => (
              <Linea key={l.id} p={p} l={l} editable={editable} />
            ))}
          </tbody>
        </table>
      </div>
      <div className="acciones mt">
        {espera && permisos.aprobar && (
          <form action={aprobar.bind(null, p.id, p.revision)}>
            <button className="btn" type="submit">{textoBotonAprobar(permisos.enviaPedidos)}</button>
          </form>
        )}
        {espera && !permisos.aprobar && <p className="sec sin-margen">Solo un Administrador puede aprobarla.</p>}
        {p.estado === "aprobada" && p.canal_pedido !== "portal" && (p.correo_pedidos || p.canal_pedido === "whatsapp") && p.correo_estado !== "pendiente" && permisos.enviar && permisos.enviaPedidos && (
          <form action={enviarCorreo.bind(null, p.id)}>
            <button className="btn" type="submit">Enviar al proveedor</button>
          </form>
        )}
        <Link className="btn sec2" href={`/ordenes/${p.id}`}>Ver la OC</Link>
        {espera && permisos.editar && (
          <form className="acciones-fila" action={rechazar.bind(null, p.id)}>
            <label className="oculto-visual" htmlFor={`rechazo-${p.id}`}>Motivo para descartar la OC N° {p.numero}</label>
            <input id={`rechazo-${p.id}`} name="motivo" type="text" required minLength={3} maxLength={300} placeholder="Motivo para descartarla" />
            <button className="btn fantasma" type="submit">Descartar</button>
          </form>
        )}
      </div>
      {premium && <LineaPremium />}
    </section>
  );
}

function TarjetaSeguimiento({ s, puedeEnviar }: { s: Seguimiento; puedeEnviar: boolean }) {
  if (s.tipo === "llega_hoy") {
    return (
      <li className="fila-dato">
        <div>
          <strong>OC N° {s.numero}</strong> de {s.proveedor} debería llegar hoy ({fechaCl(s.fecha_esperada)}).
          <div className="sec">Cuando llegue, registra la recepción: así lo que viene deja de contar como en camino.</div>
        </div>
        <Link className="btn sec2 peq" href={`/ordenes/${s.id}`}>Registrar recepción</Link>
      </li>
    );
  }
  return (
    <li className="tarjeta mb atrasada" aria-labelledby={`seg-${s.id}`}>
      <h3 id={`seg-${s.id}`}>
        OC N° {s.numero} a {s.proveedor} está atrasada
      </h3>
      <p className="sec">
        La esperábamos el {fechaCl(s.fecha_esperada)}. Falta: {s.pendiente}. Si ya llegó, <Link href={`/ordenes/${s.id}`}>registra la recepción</Link>.
      </p>
      {s.seguimiento_enviado_en && <Aviso variante="exito">Enviaste el seguimiento el {fechaHoraCl(s.seguimiento_enviado_en)}.</Aviso>}
      <details className="ayuda" open={!s.seguimiento_enviado_en}>
        <summary>Correo de seguimiento que te dejé listo</summary>
        <p>
          <strong>Para:</strong> {s.correo_pedidos ?? "falta el correo de pedidos del proveedor"}
          <br />
          <strong>Asunto:</strong> {s.asunto}
        </p>
        <pre className="borrador-correo">{s.texto}</pre>
      </details>
      {puedeEnviar && s.correo_pedidos && (
        <form className="mt" action={enviarSeguimiento.bind(null, s.id)}>
          <div className="campo">
            <label htmlFor={`nota-${s.id}`}>Nota para el proveedor (opcional)</label>
            <textarea id={`nota-${s.id}`} name="nota" maxLength={500} rows={2} />
          </div>
          <button className="btn" type="submit">Enviar al proveedor</button>
        </form>
      )}
    </li>
  );
}

function ActividadAbastin({ a }: { a: Actividad }) {
  const t = a.totales;
  return (
    <section className="tarjeta mt" aria-labelledby="t-actividad">
      <h2 id="t-actividad">Lo que hizo Abasto en los últimos 30 días</h2>
      <ul className="lista-limpia">
        <li className="fila-dato"><span>Órdenes que propuso</span><span>{num(t.propuestas, 0)}</span></li>
        <li className="fila-dato"><span>Aprobadas por tu equipo</span><span>{num(t.aprobadas, 0)}</span></li>
        <li className="fila-dato"><span>Enviadas al proveedor</span><span>{num(t.enviadas, 0)}</span></li>
        <li className="fila-dato"><span>Descartadas</span><span>{num(t.descartadas, 0)}</span></li>
        <li className="fila-dato"><span>Esperando tu aprobación</span><span>{num(t.esperando, 0)}</span></li>
        <li className="fila-dato"><span>Gasto de lo enviado (neto)</span><strong>{clp(t.gasto_clp)}</strong></li>
      </ul>
      {a.ordenes.length > 0 && (
        <div className="tabla-cont mt" role="region" aria-label="Órdenes de Abasto" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th scope="col">OC</th>
                <th scope="col">Proveedor</th>
                <th scope="col">Estado</th>
                <th scope="col" className="num">Total</th>
                <th scope="col">Propuesta</th>
                <th scope="col">Aprobó</th>
              </tr>
            </thead>
            <tbody>
              {a.ordenes.map((o) => (
                <tr key={o.id}>
                  <td><Link href={`/ordenes/${o.id}`}>N° {o.numero}</Link></td>
                  <td>{o.proveedor}</td>
                  <td>
                    {ESTADOS[o.estado] ?? o.estado}
                    {o.es_atrasada && <span className="chip rojo"> Atrasada</span>}
                    {o.motivo_rechazo && o.estado === "anulada" && <div className="sec">{o.motivo_rechazo}</div>}
                  </td>
                  <td className="num">{clp(o.monto_total_clp)}</td>
                  <td>{fechaHoraCl(o.creado_en)}</td>
                  <td>{o.aprobada_por ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default async function AbastinPropone({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [r, actividad, editar, aprobarOc, enviar, proveedores, empresa, enviaPedidos] = await Promise.all([
    llamarApi<Bandeja>("/api/v1/abastin/propuestas"),
    llamarApi<Actividad>("/api/v1/abastin/actividad"),
    puedo("ordenes_compra.editar"),
    puedo("ordenes_compra.aprobar"),
    puedo("ordenes_compra.enviar"),
    puedo("proveedores.editar"),
    puedo("empresa.editar"),
    planIncluye("envio_pedidos_proveedor"),
  ]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const b = r.datos;
  const permisos: Permisos = { editar, aprobar: aprobarOc, enviar, proveedores, enviaPedidos };
  const atrasadas = b.seguimiento.filter((s) => s.tipo === "atrasada");
  const hora = b.configuracion.hora;
  // Premium se nombra una sola vez, junto a la primera orden que en Gratis queda aprobada sin enviar.
  const conPremium = permisos.aprobar && !permisos.enviaPedidos ? b.propuestas.find(esperaAprobacion)?.id : undefined;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Órdenes por aprobar</h1>
          <p className="sec sin-margen">
            Cada día Abasto revisa tus datos y calcula las órdenes por proveedor; yo te las traigo. Tú decides: nada sale sin tu aprobación.
          </p>
          <p className="sec sin-margen">
            {hora === null ? "Revisión diaria apagada" : `Reviso cada día a las ${hora}:00`}. Última revisión: {fechaHoraCl(b.configuracion.ultima_en)}.
          </p>
        </div>
        <div className="der">
          {editar && (
            <form action={revisarAhora.bind(null, "/abastin")}>
              <button className="btn sec2" type="submit">Revisar ahora</button>
            </form>
          )}
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      <section className="tarjeta destacada mb" aria-labelledby="t-resumen">
        <h2 id="t-resumen">{b.resumen}</h2>
        <p className="sec sin-margen">Las cantidades las calcula el motor con tus datos vigentes. Si ajustas una, cuéntame el motivo.</p>
      </section>
      {b.propuestas.map((p) => (
        <TarjetaPropuesta key={p.id} p={p} permisos={permisos} premium={p.id === conPremium} />
      ))}
      {b.novedades.length > 0 && (
        <section className="mt" aria-labelledby="t-novedades">
          <h2 id="t-novedades">Novedades de proveedores</h2>
          <ul className="lista-limpia">
            {b.novedades.map((n) => (
              <li className="fila-dato" key={n.id}>
                <span>
                  <Link href={`/ordenes/${n.id}`}>OC N° {n.numero}</Link> de {n.proveedor}
                </span>
                <span>{n.estado_proveedor === "en_camino" ? "En camino" : `Confirmada: entrega el ${fechaCl(n.fecha_entrega)}`}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <section className="mt" aria-labelledby="t-seguimiento">
        <h2 id="t-seguimiento">Seguimiento de lo enviado</h2>
        {b.seguimiento.length === 0 && <p className="sec">No hay órdenes atrasadas ni que lleguen hoy.</p>}
        {atrasadas.length > 0 && <p className="sec">{atrasadas.length === 1 ? "1 orden atrasada" : `${atrasadas.length} órdenes atrasadas`}.</p>}
        <ul className="lista-limpia">
          {b.seguimiento.map((s) => (
            <TarjetaSeguimiento key={s.id} s={s} puedeEnviar={enviar} />
          ))}
        </ul>
      </section>
      {actividad.ok && <ActividadAbastin a={actividad.datos} />}
      {empresa && <ConfigAprobacionAbastin />}
      {empresa && <MisCanales />}
      {empresa && <EquipoWhatsapp />}
    </>
  );
}
