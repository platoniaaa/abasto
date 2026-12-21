import Link from "next/link";

import { clp } from "../../lib/flujo";
import { type CambioDePlan, ESTADO_SOLICITUD, MOTIVO_DESCARTE, type SolicitudPanel, fecha, plan } from "../../lib/plataforma";
import { CampoCodigo } from "../CampoCodigo";
import { anotarSolicitud, avanzarSolicitud } from "./acciones";
import { PrecioAcordado } from "./PrecioAcordado";

/** Una solicitud de plan Pago con solo las acciones de su estado (01 RF-ADM-010.CA4 y RF-ADM-011). */
export function Solicitud({ s, destino, conEmpresa = true }: { s: SolicitudPanel; destino: string; conEmpresa?: boolean }) {
  const paso = (nombre: string) => avanzarSolicitud.bind(null, s.id, s.revision, nombre, destino);
  const anual = s.periodicidad === "anual";
  const corregible = s.estado === "activo" && !s.transferencia_confirmada_en && (s.transferencia_pendiente || (!conEmpresa && Boolean(s.condiciones?.transferencia_quitada_en)));
  const corregir = s.transferencia_pendiente ? "Corregir el monto" : "Volver a pedir la transferencia";
  const abierta = ["solicitada", "llamada_agendada", "integrando"].includes(s.estado);
  // El cliente canceló con la primera transferencia sin confirmar: esa deuda no se pierde (docs/superpowers/specs/2026-11-27-cobro.md §3).
  const cancelada = s.estado === "cancelada";
  const cambio = s.cambio_de_plan ?? null;
  const descontado = s.condiciones?.cambio_de_plan;
  // Al corregir el monto: el descuento que ya tenía o, si pasó por factura, 0 hasta que el fundador diga otra cosa.
  const aCorregir: CambioDePlan | null = descontado
    ? {
        plan_actual: descontado.plan_anterior,
        ultimo_dia: "",
        sube: true,
        dias: descontado.dias,
        credito_clp: s.transferencia_pendiente ? descontado.descuento_clp + descontado.saldo_a_favor_clp : 0,
        avisos: s.transferencia_pendiente ? [] : ["Déjalo en 0 si ya lo descontaste en la factura."],
      }
    : null;
  return (
    <article className="ficha-solicitud" aria-label={`Solicitud de ${s.empresa}`}>
      <p className="sin-margen">
        {conEmpresa && (
          <>
            <Link href={`/plataforma/empresas/${s.empresa_id}`}>
              <strong>{s.empresa}</strong>
            </Link>{" "}
            ·{" "}
          </>
        )}
        <span className="chip neutro">{ESTADO_SOLICITUD[s.estado]}</span> <span className="chip gris">{plan(s.plan_codigo)}</span> <span className="chip gris">{s.periodicidad === "anual" ? "Anual" : "Mensual"}</span>{" "}
        {s.transferencia_atrasada && <span className="chip rojo">Transferencia atrasada</span>} <span className="sec">hace {s.dias_en_estado} días en este estado</span>
      </p>
      <ul className="meta">
        <li>
          <strong>{s.contacto_nombre}</strong>
        </li>
        <li>{s.contacto_correo}</li>
        {s.contacto_telefono && <li>{s.contacto_telefono}</li>}
        <li>{s.origen === "desde_abasto" ? "Desde Abasto" : "Contacto directo"}</li>
        <li>Creada el {fecha(s.creado_en)}</li>
        {s.sucursales_estimadas ? <li>{s.sucursales_estimadas} sucursales estimadas</li> : null}
        {s.fecha_llamada && <li>Puesta en marcha el {fecha(s.fecha_llamada)}</li>}
      </ul>
      {s.notas_cliente && <p className="sec sin-margen">Nota del cliente: {s.notas_cliente}</p>}
      {s.condiciones && (
        <p className="sec sin-margen">
          Condiciones al contratar: {s.condiciones.mensual_uf == null ? "precio a conversar" : `${s.condiciones.mensual_uf} UF/mes + IVA`}
          {s.condiciones.puesta_en_marcha_a_pagar_uf ? `, puesta en marcha ${s.condiciones.puesta_en_marcha_a_pagar_uf} UF` : ""}
        </p>
      )}
      {cambio && (
        <p className="sec sin-margen">
          Canceló {plan(cambio.plan_actual)}, pero lo tiene pagado hasta el {fecha(cambio.ultimo_dia)}.{" "}
          {cambio.sube ? "Sigue con ese plan hasta que actives el nuevo." : `Podrás activar ${plan(s.plan_codigo)} desde el día siguiente.`}
        </p>
      )}
      {descontado && descontado.saldo_a_favor_clp > 0 && (
        <p className="sec sin-margen">
          Quedaron {clp(descontado.saldo_a_favor_clp)} a favor del cliente por sus días de {plan(descontado.plan_anterior)}: Abasto no los descuenta solo.
        </p>
      )}
      {s.plan_codigo === "corporativo" && abierta && (
        <p className="sec sin-margen">Corporativo: además de la integración con su sistema de ventas y stock, coordina en la puesta en marcha la carga de pedidos en los portales B2B de sus proveedores.</p>
      )}
      {s.transferencia_pendiente && (
        <form action={paso("confirmar_transferencia")}>
          <p className="sec sin-margen">
            {cancelada ? "El cliente canceló sin que confirmaras su transferencia" : "Plan activo; transferencia por confirmar"} antes del{" "}
            {fecha(s.transferencia_confirmar_antes_de)}: {s.transferencia_monto}.{cancelada ? " Si el pago llega, confírmalo; si no, anúlala." : ""}
          </p>
          <button className="btn peq" type="submit">
            Confirmar transferencia
          </button>
        </form>
      )}
      {cancelada && s.transferencia_pendiente && (
        <form action={paso("anular_transferencia")} aria-label="Anular la transferencia">
          <div className="campo">
            <label htmlFor={`at-${s.id}`}>Motivo para anular la transferencia</label>
            <input id={`at-${s.id}`} name="motivo" required minLength={3} maxLength={300} />
          </div>
          <button className="btn sec2 peq" type="submit">
            Anular la transferencia
          </button>
        </form>
      )}
      {corregible && (
        <details>
          <summary className="sec">{corregir}</summary>
          <form action={paso("corregir_transferencia")} aria-label={corregir}>
            {!s.transferencia_pendiente && <p className="sec sin-margen">Para una empresa que volvió de factura a transferencia: abre un plazo nuevo para pagar.</p>}
            <PrecioAcordado id={`cp-${s.id}`} anual={anual} inicial={s.condiciones?.precio_acordado_clp} cambio={aCorregir} />
            <div className="campo">
              <label htmlFor={`cu-${s.id}`}>Puesta en marcha por pagar (UF{s.transferencia_pendiente ? "" : "; 0 si ya se pagó"})</label>
              <input id={`cu-${s.id}`} name="puesta_en_marcha_uf" type="number" min={0} step="0.01" required defaultValue={s.transferencia_pendiente ? (s.condiciones?.puesta_en_marcha_a_pagar_uf ?? 0) : ""} />
            </div>
            <div className="campo">
              <label htmlFor={`cm-${s.id}`}>Motivo</label>
              <input id={`cm-${s.id}`} name="motivo" required minLength={3} maxLength={300} />
            </div>
            <CampoCodigo id={`cc-${s.id}`} ayuda="Cambiar el monto pide el código de tu segunda clave. El monto va por correo a los Administradores. Si el plazo venció, parte uno nuevo." />
            <button className="btn sec2 peq" type="submit">
              {corregir}
            </button>
          </form>
        </details>
      )}
      {(s.estado === "solicitada" || s.estado === "llamada_agendada") && (
        <form action={paso("agendar")}>
          <div className="campo">
            <label htmlFor={`f-${s.id}`}>{s.estado === "solicitada" ? "Fecha de la llamada" : "Cambiar la fecha de la puesta en marcha"}</label>
            <input id={`f-${s.id}`} name="fecha_llamada" type="date" required defaultValue={s.fecha_llamada ?? ""} />
          </div>
          <button className="btn sec2 peq" type="submit">
            {s.estado === "solicitada" ? "Agendar llamada" : "Cambiar fecha"}
          </button>
        </form>
      )}
      {s.estado === "llamada_agendada" && (
        <form action={paso("integrar")}>
          <button className="btn peq" type="submit">
            Pasar a integrando
          </button>
        </form>
      )}
      {s.estado === "integrando" && (cambio?.sube ?? true) && (
        <form action={paso("activar")} aria-label="Activar el plan elegido">
          <PrecioAcordado id={`p-${s.id}`} anual={anual} cambio={cambio} />
          {s.condiciones?.puesta_en_marcha_a_pagar_uf ? <p className="sec sin-margen">Más {s.condiciones.puesta_en_marcha_a_pagar_uf} UF + IVA de puesta en marcha.</p> : null}
          <div className="campo">
            <label htmlFor={`c-${s.id}`}>Forma de cobro</label>
            <select id={`c-${s.id}`} name="forma_cobro" required defaultValue="transferencia">
              <option value="transferencia">Transferencia</option>
              <option value="factura">Factura</option>
            </select>
          </div>
          <div className="campo">
            <label htmlFor={`ls-${s.id}`}>Sucursales (opcional)</label>
            <input id={`ls-${s.id}`} name="limite_sucursales" type="number" min={1} />
          </div>
          <div className="campo">
            <label htmlFor={`m-${s.id}`}>Motivo (si el precio es 0)</label>
            <input id={`m-${s.id}`} name="motivo" type="text" maxLength={300} placeholder="Piloto" />
          </div>
          <button className="btn peq" type="submit">
            Activar el plan {plan(s.plan_codigo)}
          </button>
        </form>
      )}
      {abierta && (
        <details>
          <summary className="sec">Descartar o anotar</summary>
          <form action={paso("descartar")}>
            <div className="campo">
              <label htmlFor={`d-${s.id}`}>Motivo</label>
              <select id={`d-${s.id}`} name="motivo_descarte" required>
                {Object.entries(MOTIVO_DESCARTE).map(([valor, texto]) => (
                  <option key={valor} value={valor}>
                    {texto}
                  </option>
                ))}
              </select>
            </div>
            <div className="campo">
              <label htmlFor={`dt-${s.id}`}>Detalle (con «Otro»)</label>
              <input id={`dt-${s.id}`} name="motivo_descarte_texto" type="text" maxLength={300} />
            </div>
            <button className="btn sec2 peq" type="submit">
              Descartar
            </button>
          </form>
          <form action={anotarSolicitud.bind(null, s.id, s.revision, destino)}>
            <div className="campo">
              <label htmlFor={`n-${s.id}`}>Notas internas</label>
              <textarea id={`n-${s.id}`} name="notas" rows={2} maxLength={1000} defaultValue={s.notas ?? ""} />
            </div>
            <button className="btn fantasma peq" type="submit">
              Guardar notas
            </button>
          </form>
        </details>
      )}
    </article>
  );
}
