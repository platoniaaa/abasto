// Panel del fundador: cobro mensual por transferencia (docs/superpowers/specs/2026-11-27-cobro.md). Sin un monto, el cobro está
// apagado: nadie recibe cobros, avisos de pago ni bloqueos. La mora solo cambia los avisos; suspender sigue siendo tu decisión.
import type { Metadata } from "next";
import { Aviso } from "../../../componentes/Aviso";
import { pesos } from "../../../componentes/plan/Cobro";
import { llamarApi } from "../../../lib/api";
import { fecha } from "../../../lib/plataforma";
import { CampoCodigo } from "../../CampoCodigo";
import { anularCobro, guardarCobro, marcarCobroPagado } from "./acciones";
import { type ContratadoEnUf, ContratadosEnUf } from "./ContratadosEnUf";

export const metadata: Metadata = { title: "Cobro mensual" };

type CodigoCobrable = "una_sucursal" | "pago" | "corporativo";
type Configuracion = {
  montos_clp: Record<CodigoCobrable, number | null>;
  descuento_pct: number;
  dias_para_pagar: number;
  dias_mora: number;
  dias_aviso_suspension: number | null;
  primer_periodo: string | null;
};
type Vista = { configuracion: Configuracion; encendido: boolean; revision: number; contratados_en_uf: ContratadoEnUf[] };
type CobroPanel = {
  id: string;
  empresa_id: string;
  empresa: string;
  mes: string;
  monto_clp: number;
  vence_el: string;
  estado: string;
  estado_mora: string | null;
  referencia: string;
  revision: number;
};

const PLANES: [CodigoCobrable, string][] = [
  ["pago", "Premium"],
  ["corporativo", "Corporativo"],
  ["una_sucursal", "1 sucursal (no se ofrece)"],
];
const MORA: Record<string, string> = { por_pagar: "Por pagar", vencido: "Vencido", en_mora: "En mora", para_suspender: "Para decidir suspensión" };

export default async function CobroPanelPagina({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [r, rl] = await Promise.all([llamarApi<Vista>("/api/v1/plataforma/cobro"), llamarApi<CobroPanel[]>("/api/v1/plataforma/cobros?estado=pendiente")]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const { configuracion: c, encendido, revision, contratados_en_uf } = r.datos;
  const pendientes = rl.ok ? rl.datos : [];
  return (
    <>
      <h1>Cobro mensual</h1>
      {error && <Aviso variante="error">{error}</Aviso>}
      {ok && <Aviso variante="exito">{ok}</Aviso>}
      <Aviso variante="info">
        {encendido
          ? `El cobro está encendido desde ${c.primer_periodo ?? "—"}. Cada mes se emite el cobro y se avisa a los Administradores.`
          : "El cobro está apagado: no hay ningún monto. Nadie recibe cobros ni avisos de pago y Abasto sigue gratis."}
      </Aviso>
      <ContratadosEnUf filas={contratados_en_uf ?? []} />
      <form className="tarjeta form-grid" action={guardarCobro}>
        <input type="hidden" name="revision" value={revision} />
        <fieldset className="campo">
          <legend>Monto mensual por plan (pesos, neto + IVA; vacío = no se cobra)</legend>
          {PLANES.map(([codigo, nombre]) => (
            <div key={codigo} className="campo">
              <label htmlFor={`m-${codigo}`}>{nombre}</label>
              <input id={`m-${codigo}`} name={`monto_${codigo}`} type="number" min={0} max={10000000} step={1} defaultValue={c.montos_clp[codigo] ?? ""} />
            </div>
          ))}
          <p className="sec sin-margen">
            Un plan vacío o en 0 no se cobra a nadie, aunque la empresa tenga precio acordado. Con el plan encendido, si a una empresa le acordaste un precio en
            pesos se cobra ese. Solo a empresas que pagan por transferencia; con factura no hay cobro ni recordatorios. Encenderlo cobra desde el mes siguiente.
          </p>
        </fieldset>
        <div className="campo">
          <label htmlFor="desc">Descuento para todos (%)</label>
          <input id="desc" name="descuento_pct" type="number" min={0} max={100} step="0.01" defaultValue={c.descuento_pct} />
        </div>
        <div className="campo">
          <label htmlFor="dp">Días para pagar desde que se emite el cobro</label>
          <input id="dp" name="dias_para_pagar" type="number" min={1} max={60} required defaultValue={c.dias_para_pagar} />
        </div>
        <div className="campo">
          <label htmlFor="dm">Días de atraso para quedar en mora</label>
          <input id="dm" name="dias_mora" type="number" min={1} max={90} required defaultValue={c.dias_mora} />
        </div>
        <div className="campo">
          <label htmlFor="ds">Días de atraso para proponerte la suspensión (vacío = nunca)</label>
          <input id="ds" name="dias_aviso_suspension" type="number" min={1} max={180} defaultValue={c.dias_aviso_suspension ?? ""} />
        </div>
        <div className="campo">
          <label htmlFor="mot">Motivo del cambio</label>
          <input id="mot" name="motivo" required minLength={3} maxLength={300} />
        </div>
        <CampoCodigo id="codigo-cobro" ayuda="Cambiar el cobro pide el código de tu segunda clave." />
        <div>
          <button className="btn" type="submit">
            Guardar cobro
          </button>
        </div>
      </form>
      <section className="tarjeta" aria-labelledby="t-pendientes">
        <h2 id="t-pendientes">Cobros pendientes</h2>
        {pendientes.length === 0 && <p className="sec">No hay cobros pendientes.</p>}
        {pendientes.map((x) => (
          <div key={x.id} className="ficha-solicitud">
            <ul className="meta">
              <li>
                <a href={`/plataforma/empresas/${x.empresa_id}`}>{x.empresa}</a>
              </li>
              <li>{x.mes}</li>
              <li>
                <strong>{pesos(x.monto_clp)} + IVA</strong>
              </li>
              <li>Vence el {fecha(x.vence_el)}</li>
              <li>{MORA[x.estado_mora ?? ""] ?? x.estado_mora}</li>
              <li>{x.referencia}</li>
            </ul>
            {x.estado_mora === "para_suspender" && <p className="sec sin-margen">Lleva mucho atraso. Suspender es tu decisión, desde la ficha de la empresa.</p>}
            <form action={marcarCobroPagado.bind(null, x.id, x.revision)}>
              <button className="btn peq" type="submit">
                Marcar pagado
              </button>
            </form>
            <form action={anularCobro.bind(null, x.id, x.revision)}>
              <label htmlFor={`an-${x.id}`}>Motivo para anular</label>
              <input id={`an-${x.id}`} name="motivo" required minLength={3} maxLength={300} />
              <button className="btn sec2 peq" type="submit">
                Anular
              </button>
            </form>
          </div>
        ))}
      </section>
    </>
  );
}
