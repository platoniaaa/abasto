// Panel del fundador: precios de los planes en UF + IVA y condiciones de contratación (decisión del 18-11-2026; 01 §6.4).
// Cada cambio es una fila nueva de `configuracion_plataforma` (no código) y queda auditado.
import type { Metadata } from "next";
import { Fragment } from "react";

import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import type { CodigoPlan, Precios } from "../../../lib/planes";
import { guardarPrecios, guardarTopeIa } from "../acciones";
import { CampoCodigo } from "../../CampoCodigo";

export const metadata: Metadata = { title: "Precios y contratación" };

type TopeIa = { codigo: string; nombre: string; ia_tope_mensual_usd: number; revision: number };

type CampoCuenta = "banco" | "tipo_cuenta" | "numero" | "titular" | "rut" | "correo";

const CUENTA: [CampoCuenta, string, number][] = [
  ["banco", "Banco", 80],
  ["tipo_cuenta", "Tipo de cuenta", 40],
  ["numero", "Número de cuenta", 30],
  ["titular", "Titular", 120],
  ["rut", "RUT del titular", 12],
  ["correo", "Correo para el comprobante del banco", 254],
];

type Condiciones = {
  precios: Precios;
  transferencia_datos: string | null;
  transferencia_cuenta: Partial<Record<CampoCuenta | "otros", string>> | null;
  transferencia_plazo_confirmacion_dias: number;
  enlace_agenda: string | null;
  revision: number;
};

// «1 sucursal» no se ofrece (cambio del fundador del 18-11-2026): su precio se conserva y no se edita aquí.
const NOMBRES: [CodigoPlan, string][] = [
  ["pago", "Premium"],
  ["corporativo", "Corporativo"],
];

export default async function PreciosPanel({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [r, rt] = await Promise.all([llamarApi<Condiciones>("/api/v1/plataforma/precios"), llamarApi<TopeIa[]>("/api/v1/plataforma/topes_ia")]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const c = r.datos;
  return (
    <>
      <h1>Precios y contratación</h1>
      {error && <Aviso variante="error">{error}</Aviso>}
      {ok && <Aviso variante="exito">{ok}</Aviso>}
      <form className="tarjeta form-grid" action={guardarPrecios}>
        <input type="hidden" name="revision" value={c.revision} />
        {NOMBRES.map(([codigo, nombre]) => {
          const p = c.precios.planes[codigo] ?? { mensual_uf: null, sucursal_adicional_uf: null, puesta_en_marcha_uf: 0, puesta_en_marcha_gratis_anual: false };
          return (
            <fieldset key={codigo} className="campo">
              <legend>{nombre} (UF + IVA)</legend>
              <label htmlFor={`${codigo}-m`}>Mensual (UF{codigo === "corporativo" ? ", vacío = a conversar" : ""})</label>
              <input id={`${codigo}-m`} name={`${codigo}_mensual_uf`} type="number" min={0} step="0.01" required={codigo !== "corporativo"} defaultValue={p.mensual_uf ?? ""} />
              <label htmlFor={`${codigo}-s`}>Por sucursal adicional (UF, vacío si no aplica)</label>
              <input id={`${codigo}-s`} name={`${codigo}_sucursal_adicional_uf`} type="number" min={0} step="0.01" defaultValue={p.sucursal_adicional_uf ?? ""} />
              <label htmlFor={`${codigo}-p`}>Puesta en marcha (UF, 0 = sin instalación)</label>
              <input id={`${codigo}-p`} name={`${codigo}_puesta_en_marcha_uf`} type="number" min={0} step="0.01" defaultValue={p.puesta_en_marcha_uf} />
              <label className="opcion">
                <input type="checkbox" name={`${codigo}_gratis_anual`} value="1" defaultChecked={p.puesta_en_marcha_gratis_anual} /> Puesta en marcha gratis con contrato anual
              </label>
            </fieldset>
          );
        })}
        <fieldset className="campo">
          <legend>Cuenta para transferencias (al menos el banco y el número; es lo que ve el cliente)</legend>
          {!c.transferencia_cuenta && c.transferencia_datos && (
            <p className="sec">Hoy está guardada como texto (en «Otros datos») y no alcanza para cobrar por transferencia. Cárgala por campo.</p>
          )}
          {CUENTA.map(([campo, nombre, largo]) => (
            <Fragment key={campo}>
              <label htmlFor={`cuenta-${campo}`}>{nombre}</label>
              <input id={`cuenta-${campo}`} name={`cuenta_${campo}`} type={campo === "correo" ? "email" : "text"} maxLength={largo} defaultValue={c.transferencia_cuenta?.[campo] ?? ""} />
            </Fragment>
          ))}
          <label htmlFor="cuenta-otros">Otros datos (los ve el cliente tal como los escribas)</label>
          <textarea id="cuenta-otros" name="cuenta_otros" rows={3} maxLength={500} defaultValue={c.transferencia_cuenta ? (c.transferencia_cuenta.otros ?? "") : (c.transferencia_datos ?? "")} />
        </fieldset>
        <div className="campo">
          <label htmlFor="tp">Días para confirmar la transferencia antes del aviso</label>
          <input id="tp" name="transferencia_plazo_confirmacion_dias" type="number" min={1} max={60} required defaultValue={c.transferencia_plazo_confirmacion_dias} />
        </div>
        <div className="campo">
          <label htmlFor="ea">Enlace de agenda (https://)</label>
          <input id="ea" name="enlace_agenda" type="url" maxLength={300} defaultValue={c.enlace_agenda ?? ""} />
        </div>
        <div className="campo">
          <label htmlFor="mo">Motivo del cambio</label>
          <input id="mo" name="motivo" required minLength={3} maxLength={300} />
        </div>
        <CampoCodigo id="codigo-precios" ayuda="Cambiar los precios pide el código de tu segunda clave." />
        <div>
          <button className="btn" type="submit">Guardar precios</button>
        </div>
      </form>
      <section className="tarjeta mt" aria-labelledby="t-topes">
        <h2 id="t-topes">Tope mensual de gasto de IA por plan (USD)</h2>
        <p className="sec">Al 80 % y al 100 % se avisa a los Administradores de la empresa; con el tope alcanzado Abastín no consulta el modelo hasta el mes siguiente.</p>
        {rt.ok &&
          rt.datos.map((t) => (
            <form key={t.codigo} className="form-grid mb" action={guardarTopeIa.bind(null, t.codigo, t.revision)} aria-label={`Tope de IA de ${t.nombre}`}>
              <div className="campo">
                <label htmlFor={`tope-${t.codigo}`}>{t.nombre}</label>
                <input id={`tope-${t.codigo}`} name="ia_tope_mensual_usd" type="number" min={0} max={10000} step="0.01" required defaultValue={t.ia_tope_mensual_usd} />
              </div>
              <div className="campo">
                <label htmlFor={`tope-m-${t.codigo}`}>Motivo</label>
                <input id={`tope-m-${t.codigo}`} name="motivo" required minLength={3} maxLength={300} />
              </div>
              <div>
                <button className="btn sec2" type="submit">Guardar tope</button>
              </div>
            </form>
          ))}
      </section>
    </>
  );
}
