import Link from "next/link";

import { fecha } from "../../lib/plataforma";

/** Estados del cobro que ve el cliente (docs/superpowers/specs/2026-11-27-cobro.md). La mora nunca borra ni bloquea datos. */
export type EstadoCobro = "por_pagar" | "vencido" | "en_mora";

export type CobroPendiente = {
  id: string;
  periodo: string;
  mes: string;
  plan_codigo: string;
  monto_clp: number;
  vence_el: string;
  estado_mora: EstadoCobro;
  referencia: string;
};

export type CobroMensual = {
  estado: EstadoCobro;
  pendientes: CobroPendiente[];
  total_clp: number;
  transferencia_datos: string | null;
  correo_comprobante: string | null;
};

export type AvisoCobro = { estado: EstadoCobro; total_clp: number; mes: string; vence_el: string };
export type CorreoRebotado = { id: string; destinatario: string; rebote_tipo: "rebote" | "queja"; rebotado_en: string };

export const pesos = (monto: number) => `$${monto.toLocaleString("es-CL")}`;

const ESTADO: Record<EstadoCobro, string> = { por_pagar: "Por pagar", vencido: "Vencido", en_mora: "Atrasado" };

/** Sección «Cobro mensual» de Plan y soporte. Sin cobros pendientes (o con el cobro apagado) no se muestra nada. */
export function SeccionCobro({ cobro }: { cobro: CobroMensual | null }) {
  if (!cobro || cobro.pendientes.length === 0) return null;
  const atrasado = cobro.estado !== "por_pagar";
  return (
    <section className="tarjeta mb" aria-labelledby="t-cobro">
      <h2 id="t-cobro">Cobro mensual</h2>
      {atrasado && (
        <div className="aviso alerta" role="status">
          <p>
            Tienes un pago atrasado. Tus datos están a salvo y puedes seguir usando Abasto; cuando pagues, envía el comprobante
            {cobro.correo_comprobante ? ` a ${cobro.correo_comprobante}` : ""}.
          </p>
        </div>
      )}
      <table className="tabla">
        <thead>
          <tr>
            <th scope="col">Mes</th>
            <th scope="col">Monto</th>
            <th scope="col">Vence</th>
            <th scope="col">Estado</th>
            <th scope="col">Referencia</th>
          </tr>
        </thead>
        <tbody>
          {cobro.pendientes.map((c) => (
            <tr key={c.id}>
              <td>{c.mes}</td>
              <td>{pesos(c.monto_clp)} + IVA</td>
              <td>{fecha(c.vence_el)}</td>
              <td>{ESTADO[c.estado_mora]}</td>
              <td>{c.referencia}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {cobro.pendientes.length > 1 && (
        <p>
          Total pendiente: <strong>{pesos(cobro.total_clp)} + IVA</strong>.
        </p>
      )}
      {cobro.transferencia_datos ? (
        <>
          <p className="sin-margen">Datos para transferir (usa la referencia en el comentario):</p>
          <p className="pre-linea">{cobro.transferencia_datos}</p>
        </>
      ) : (
        <p className="sec">Te escribiremos con los datos para transferir.</p>
      )}
    </section>
  );
}

/** Franja de todas las pantallas para el Administrador: pago atrasado y correos que no llegaron. */
export function AvisosDelPlan({
  cobro,
  rebotados,
  ocultarRebotes,
}: {
  cobro: AvisoCobro | null;
  rebotados: CorreoRebotado[];
  /** Acción de «Entendido»: oculta los rebotes ya vistos en este navegador (no cambia datos). */
  ocultarRebotes?: (datos: FormData) => void | Promise<void>;
}) {
  return (
    <>
      {cobro && (
        <div className="aviso alerta franja-cobro" role="status">
          <p>
            <strong>Tienes un pago atrasado</strong> de {pesos(cobro.total_clp)} + IVA (cobro de {cobro.mes}, venció el {fecha(cobro.vence_el)}). Tus datos
            están a salvo y puedes seguir usando Abasto.
          </p>
          <Link href="/plan" className="btn peq">
            Ver cómo pagar
          </Link>
        </div>
      )}
      {rebotados.length > 0 && (
        <div className="aviso alerta franja-rebote" role="status">
          {rebotados.map((r) => (
            <p key={r.id} className="sin-margen">
              {r.rebote_tipo === "queja"
                ? `${r.destinatario} marcó un correo de Abasto como no deseado: ya no le escribiremos.`
                : `No pudimos entregar un correo a ${r.destinatario}. Revisa que la dirección esté bien.`}
            </p>
          ))}
          {ocultarRebotes && (
            <form action={ocultarRebotes}>
              <input type="hidden" name="hasta" value={rebotados[0]?.rebotado_en ?? ""} />
              <button className="btn sec2 peq" type="submit">
                Entendido
              </button>
            </form>
          )}
        </div>
      )}
    </>
  );
}

/** Los rebotes más nuevos que lo que la persona ya marcó «Entendido» en este navegador. */
export function rebotesSinVer(rebotados: CorreoRebotado[], vistosHasta: string | undefined): CorreoRebotado[] {
  const limite = vistosHasta ? Date.parse(vistosHasta) : Number.NaN;
  return Number.isNaN(limite) ? rebotados : rebotados.filter((r) => Date.parse(r.rebotado_en) > limite);
}
