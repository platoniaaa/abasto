import type { Metadata } from "next";
import { randomUUID } from "node:crypto";

import { ChevronLeft } from "lucide-react";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { clp, num } from "../../../../lib/flujo";
import { puedo } from "../../../../lib/rol";
import { ChipTraslado } from "../estado";

export const metadata: Metadata = { title: "Traslado" };

type Detalle = {
  traslado: {
    id: string;
    revision: number;
    numero: number;
    estado: string;
    estado_texto: string;
    tipo: string;
    origen: string;
    destino: string;
    fecha_envio: string | null;
    fecha_recepcion: string | null;
    tiene_diferencia: boolean;
    motivo_anulacion: string | null;
    valor_clp: number;
    origen_mio: boolean;
    destino_mio: boolean;
    creado_por: string | null;
    creado_en: string;
    aprobado_por: string | null;
    aprobado_en: string | null;
    preparado_por: string | null;
    preparado_en: string | null;
    enviado_por: string | null;
    enviado_en: string | null;
    recibido_en: string | null;
  };
  lineas: {
    id: string;
    codigo: string;
    descripcion: string | null;
    unidad_base: string | null;
    cantidad_sugerida: number | null;
    cantidad_enviada: number;
    cantidad_recibida: number;
    costo_unitario_clp: number | null;
  }[];
  recepciones: { id: string; fecha_recepcion: string; codigo: string; cantidad: number; registrada_por: string | null }[];
};

type Resultado = { ok: true } | { ok: false; error: { mensaje: string; campos?: { mensaje: string }[] } };

const hoySantiago = () => new Date().toLocaleDateString("sv-SE", { timeZone: "America/Santiago" });
const fechaCl = (iso: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("-") : "—");
const instante = (iso: string) => new Date(iso).toLocaleString("es-CL", { timeZone: "America/Santiago", dateStyle: "short", timeStyle: "short" });

function volver(id: string, r: Resultado, ok: string): never {
  if (!r.ok) redirect(`/traslados/${id}?error=${encodeURIComponent(r.error.campos?.[0]?.mensaje ?? r.error.mensaje)}`);
  redirect(`/traslados/${id}?ok=${encodeURIComponent(ok)}`);
}

async function transicion(id: string, revision: number, accion: string, ok: string, datos?: FormData) {
  "use server";
  const motivo = datos ? String(datos.get("motivo") ?? "").trim() : "";
  const idempotencia = accion === "anular" ? randomUUID() : undefined;
  volver(id, await llamarApi(`/api/v1/traslados/${id}/${accion}`, { metodo: "POST", cuerpo: motivo ? { motivo } : undefined, revision, idempotencia }), ok);
}

async function despachar(id: string, revision: number, lineas: string[], datos: FormData) {
  "use server";
  const cuerpo = {
    fecha_envio: String(datos.get("fecha_envio") ?? hoySantiago()),
    lineas: lineas.map((l) => ({ traslado_linea_id: l, cantidad: String(datos.get(`enviado_${l}`) || "0") })),
  };
  const r = await llamarApi(`/api/v1/traslados/${id}/enviar`, { metodo: "POST", cuerpo, revision, idempotencia: randomUUID() });
  volver(id, r, "Despachado: lo que salió cuenta como en camino para el destino.");
}

async function recibir(id: string, revision: number, lineas: string[], datos: FormData) {
  "use server";
  const cuerpo = {
    fecha_recepcion: String(datos.get("fecha_recepcion") ?? hoySantiago()),
    terminar: datos.get("terminar") === "si",
    lineas: lineas.map((l) => ({ traslado_linea_id: l, cantidad: String(datos.get(`recibido_${l}`) || "0") })),
  };
  const r = await llamarApi<{ estado_texto: string }>(`/api/v1/traslados/${id}/recibir`, { metodo: "POST", cuerpo, revision, idempotencia: randomUUID() });
  volver(id, r, r.ok ? `Recepción guardada. El traslado queda: ${r.datos.estado_texto}.` : "");
}

export default async function Traslado({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { id } = await params;
  const { error, ok } = await searchParams;
  const [r, puedeEditar, puedeAprobar, puedeDespachar, puedeRecibir] = await Promise.all([
    llamarApi<Detalle>(`/api/v1/traslados/${id}`),
    puedo("traslados.editar"),
    puedo("traslados.aprobar"),
    puedo("traslados.despachar"),
    puedo("traslados.recibir"),
  ]);
  if (!r.ok) {
    if (r.estado === 404 || r.estado === 422) notFound();
    return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  }
  const { traslado: t, lineas, recepciones } = r.datos;
  const despachable = puedeDespachar && t.origen_mio && (t.estado === "aprobado" || t.estado === "en_preparacion");
  const recibible = puedeRecibir && t.destino_mio && (t.estado === "enviado" || t.estado === "recibido_parcial");
  const anulable = (t.estado === "borrador" && puedeEditar) || ((t.estado === "aprobado" || t.estado === "en_preparacion") && puedeAprobar);
  const salio = ["enviado", "recibido_parcial", "recibido"].includes(t.estado);
  const pendientes = lineas.filter((l) => l.cantidad_recibida < l.cantidad_enviada);
  const pasos: [string, string | null, string | null][] = [
    ["Armado", t.creado_por, t.creado_en],
    ["Aprobado", t.aprobado_por, t.aprobado_en],
    ["En preparación", t.preparado_por, t.preparado_en],
    ["Despachado", t.enviado_por, t.enviado_en],
    ["Recibido", null, t.recibido_en],
  ];
  return (
    <>
      <Link className="volver" href="/traslados">
        <ChevronLeft size={20} strokeWidth={1.75} aria-hidden="true" />
        Traslados
      </Link>
      <div className="encabezado">
        <div>
          <div className="titulo-estado">
            <h1>Traslado N° {t.numero}</h1>
            <ChipTraslado estado={t.estado} texto={t.estado_texto} />
            {t.tiene_diferencia && <span className="chip amarillo">Llegó con diferencia</span>}
          </div>
          <ul className="meta">
            <li>
              Desde <strong>{t.origen}</strong> a <strong>{t.destino}</strong>
            </li>
            <li>{clp(t.valor_clp)}</li>
            {t.fecha_envio && <li>Despachado el {fechaCl(t.fecha_envio)}</li>}
          </ul>
        </div>
        <div className="der">
          {t.estado !== "borrador" && t.estado !== "anulado" && (
            <a className="btn sec2" href={`/flujo/archivo/traslados/${id}/pdf`}>Descargar documento de traslado</a>
          )}
          {t.estado === "borrador" && puedeAprobar && (
            <form action={transicion.bind(null, id, t.revision, "aprobar", "Aprobaste el traslado: el origen ya lo puede preparar.")}>
              <button className="btn" type="submit">Aprobar traslado</button>
            </form>
          )}
          {t.estado === "aprobado" && despachable && (
            <form action={transicion.bind(null, id, t.revision, "preparar", "Quedó en preparación. Descarga el documento para armar el despacho.")}>
              <button className="btn sec2" type="submit">Empezar a preparar</button>
            </form>
          )}
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {t.estado === "borrador" && !puedeAprobar && (
        <div className="aviso info" role="status"><p>Nada se traslada sin aprobación: el traslado espera que un Administrador lo apruebe.</p></div>
      )}
      {t.motivo_anulacion && <div className="aviso alerta" role="status"><p>Anulado: {t.motivo_anulacion}</p></div>}

      <div className="tabla-cont" role="region" aria-label="Productos del traslado" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Código</th>
              <th scope="col">Descripción</th>
              <th scope="col" className="num">Sugerido</th>
              <th scope="col" className="num">{salio ? "Enviado" : "A enviar"}</th>
              {salio && <th scope="col" className="num">Recibido</th>}
              <th scope="col" className="num">Costo</th>
            </tr>
          </thead>
          <tbody>
            {lineas.map((l) => (
              <tr key={l.id}>
                <td className="cod">{l.codigo}</td>
                <td>{l.descripcion}</td>
                <td className="num">{num(l.cantidad_sugerida)}</td>
                <td className="num">{num(l.cantidad_enviada)}</td>
                {salio && <td className="num">{num(l.cantidad_recibida)}</td>}
                <td className="num">{l.costo_unitario_clp === null ? "—" : clp(l.costo_unitario_clp)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {despachable && (
        <section className="tarjeta mt" aria-labelledby="t-desp">
          <h2 id="t-desp">Despachar desde {t.origen}</h2>
          <p className="sec">Anota lo que realmente sale, hasta lo aprobado. Registra también este traslado en tu sistema de ventas, para que tu próxima carga de stock ya lo muestre fuera de {t.origen}.</p>
          <form action={despachar.bind(null, id, t.revision, lineas.map((l) => l.id))}>
            <div className="form-grid">
              <div className="campo">
                <label htmlFor="fecha_envio">Fecha de envío</label>
                <input id="fecha_envio" name="fecha_envio" type="date" required defaultValue={hoySantiago()} max={hoySantiago()} />
              </div>
              {lineas.map((l) => (
                <div className="campo" key={l.id}>
                  <label htmlFor={`enviado_${l.id}`}>{l.descripcion || l.codigo} (aprobado {num(l.cantidad_enviada)} u)</label>
                  <input id={`enviado_${l.id}`} name={`enviado_${l.id}`} type="number" min={0} max={l.cantidad_enviada} step="any" defaultValue={l.cantidad_enviada} />
                </div>
              ))}
            </div>
            <button className="btn mt" type="submit">Marcar como despachado</button>
          </form>
        </section>
      )}

      {recibible && (
        <section className="tarjeta mt" aria-labelledby="t-rec">
          <h2 id="t-rec">Recibir en {t.destino}</h2>
          <p className="sec">Anota cuánto llegó. Si falta algo y no va a llegar, márcalo como terminado: queda con diferencia.</p>
          <form action={recibir.bind(null, id, t.revision, pendientes.map((l) => l.id))}>
            <div className="form-grid">
              <div className="campo">
                <label htmlFor="fecha_recepcion">Fecha de recepción</label>
                <input id="fecha_recepcion" name="fecha_recepcion" type="date" required defaultValue={hoySantiago()} max={hoySantiago()} min={t.fecha_envio ?? undefined} />
              </div>
              {pendientes.map((l) => (
                <div className="campo" key={l.id}>
                  <label htmlFor={`recibido_${l.id}`}>{l.descripcion || l.codigo} (faltan {num(l.cantidad_enviada - l.cantidad_recibida)} u)</label>
                  <input id={`recibido_${l.id}`} name={`recibido_${l.id}`} type="number" min={0} step="any" defaultValue={l.cantidad_enviada - l.cantidad_recibida} />
                </div>
              ))}
              <div className="campo">
                <label>
                  <input type="checkbox" name="terminar" value="si" /> No va a llegar más: dar por terminado
                </label>
              </div>
            </div>
            <button className="btn mt" type="submit">Guardar recepción</button>
          </form>
        </section>
      )}

      {anulable && (
        <form className="tarjeta filtros mt" action={transicion.bind(null, id, t.revision, "anular", "Anulaste el traslado.")}>
          <div className="campo">
            <label htmlFor="motivo-anular">Anular con motivo</label>
            <input id="motivo-anular" name="motivo" type="text" required minLength={3} maxLength={300} />
          </div>
          <button className="btn fantasma" type="submit">Anular traslado</button>
        </form>
      )}

      <section className="tarjeta mt" aria-labelledby="t-hist">
        <h2 id="t-hist">Historia</h2>
        <ul className="lista-limpia">
          {pasos
            .filter(([, , cuando]) => cuando !== null)
            .map(([paso, quien, cuando]) => (
              <li className="fila-dato" key={paso}>
                <span>
                  {paso}
                  {quien && <span className="sec">{quien}</span>}
                </span>
                <span>{instante(cuando as string)}</span>
              </li>
            ))}
          {recepciones.map((x) => (
            <li className="fila-dato" key={x.id}>
              <span>
                Llegaron {num(x.cantidad)} u de {x.codigo}
                {x.registrada_por && <span className="sec">{x.registrada_por}</span>}
              </span>
              <span>{fechaCl(x.fecha_recepcion)}</span>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
