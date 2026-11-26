import type { components } from "../../../../api/esquema";
import { clp, num } from "../../../../lib/flujo";
import { elegirModelo } from "./acciones";

export type VistaModelos = components["schemas"]["VistaModelosSalida"];
type Opcion = VistaModelos["opciones"][number];

/** Días hábiles con los corridos entre paréntesis: lo que alcanza lo que tienes más lo que pides. */
function cobertura(o: Opcion) {
  if (o.cobertura_dias_habiles == null) return "—";
  const corridos = o.cobertura_dias_corridos == null ? "" : ` (${num(o.cobertura_dias_corridos, 0)} corridos)`;
  return `${num(o.cobertura_dias_habiles, 0)} hábiles${corridos}`;
}

/**
 * La tabla del selector de modelo (confianza T4): para cada modelo, la cantidad, el monto y los días de cobertura que calcula el
 * motor, con las marcas «Lo sugiere Abasto» y «Actual». Guardar manda la elección a la API, que la registra como decisión de la
 * persona. Todos los números vienen de la API: aquí solo se muestran.
 */
export function TablaModelos({
  vista,
  productoIds,
  destino,
  tabla = null,
  confirmar = false,
}: {
  vista: VistaModelos;
  productoIds: string[];
  destino: string;
  tabla?: string | null;
  confirmar?: boolean;
}) {
  const varios = vista.n_productos > 1;
  // Con un producto, la persona puede escribir cuántas unidades quiere mantener; si no, queda el mínimo de la vista previa.
  const minimoVista = vista.filas
    .map((f) => f.opciones.find((o) => o.modo === "minimo_fijo")?.minimo_fijo)
    .filter((m): m is number => m != null);
  const opcionMinimo = vista.opciones.find((o) => o.modo === "minimo_fijo");
  const pedirMinimo = !varios && opcionMinimo != null && !opcionMinimo.todas_bloqueadas;
  return (
    <form action={elegirModelo.bind(null, productoIds, destino, tabla)} className="form-col" aria-label="Cambiar modelo">
      <p className="sec sin-margen">{vista.leyenda}</p>
      {varios && <p className="sin-margen">{vista.n_productos} productos: cantidades y montos sumados, días de cobertura al medio.</p>}
      <div className="tabla-cont">
        <table>
          <caption className="oculto-visual">Qué pasaría con cada modelo</caption>
          <thead>
            <tr>
              <th scope="col">Modelo</th>
              <th scope="col" className="num">Cantidad</th>
              <th scope="col" className="num">Monto</th>
              <th scope="col" className="num">Días de cobertura</th>
              <th scope="col">Nota</th>
            </tr>
          </thead>
          <tbody>
            {vista.opciones.map((o) => (
              <tr key={o.modo}>
                <td>
                  <label className="check">
                    <input type="radio" name="modo" value={o.modo} disabled={o.todas_bloqueadas} defaultChecked={o.es_actual} required />
                    {o.texto_modo}
                  </label>{" "}
                  {o.es_del_motor && <span className="chip verde">Lo sugiere Abasto</span>}{" "}
                  {o.es_actual && <span className="chip">Actual</span>}
                </td>
                <td className="num">{num(o.sugerido, 0)} u</td>
                <td className="num">{clp(o.monto_clp)}</td>
                <td className="num">{cobertura(o)}</td>
                <td>
                  {o.bloqueado && <div className="sec">{o.bloqueado}</div>}
                  {o.nota && <div className="sec">{o.nota}</div>}
                  {o.es_provisional && <div className="sec">Provisional: para pedirlo igual marcas «Entiendo que es provisional».</div>}
                </td>
              </tr>
            ))}
            <tr>
              <td colSpan={5}>
                <label className="check">
                  <input type="radio" name="modo" value="" />
                  Volver al que elige Abasto
                </label>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className="sec sin-margen">{vista.pie}</p>
      {pedirMinimo && (
        <div className="campo">
          <label htmlFor="modelo-minimo">Si eliges mínimo fijo: cuántas unidades quieres tener (opcional)</label>
          <input
            id="modelo-minimo"
            name="minimo_fijo"
            inputMode="decimal"
            maxLength={20}
            placeholder={minimoVista.length > 0 ? `Si lo dejas en blanco: ${num(Math.max(...minimoVista), 0)} u` : "Unidades"}
          />
        </div>
      )}
      <div className="campo">
        <label htmlFor="modelo-motivo">Motivo (opcional)</label>
        <input id="modelo-motivo" name="motivo" maxLength={300} placeholder="Por qué lo cambias" />
      </div>
      {confirmar && (
        <label className="check">
          <input type="checkbox" name="confirmar_cobertura" required />
          Sí, quiero mantener ese stock igual
        </label>
      )}
      <div className="acciones-fila">
        <button className="btn" type="submit">Guardar</button>
      </div>
    </form>
  );
}
