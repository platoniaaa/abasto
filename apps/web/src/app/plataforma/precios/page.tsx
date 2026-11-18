// Panel del fundador: precios de los planes en UF + IVA y condiciones de contratación (decisión del 18-11-2026; 01 §6.4).
// Cada cambio es una fila nueva de `configuracion_plataforma` (no código) y queda auditado.
import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import type { CodigoPlan, Precios } from "../../../lib/planes";
import { guardarPrecios } from "../acciones";

type Condiciones = {
  precios: Precios;
  transferencia_datos: string | null;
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
  const r = await llamarApi<Condiciones>("/api/v1/plataforma/precios");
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
        <div className="campo">
          <label htmlFor="td">Datos de transferencia</label>
          <textarea id="td" name="transferencia_datos" rows={3} maxLength={500} defaultValue={c.transferencia_datos ?? ""} />
        </div>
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
        <div>
          <button className="btn" type="submit">Guardar precios</button>
        </div>
      </form>
    </>
  );
}
