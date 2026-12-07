import { marcarNoReponer, volverAReponer } from "../acciones";

export type MarcaNoReponer = { politica_id: string | null; motivo: string; desde: string | null; sucursal_id: string | null; sucursal: string | null; aviso?: string | null };
type Sucursal = { id: string; nombre: string };

const fechaCl = (iso: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("-") : "hoy");
const hoySantiago = () => new Date().toLocaleDateString("sv-SE", { timeZone: "America/Santiago" });

export function textoMarca(m: MarcaNoReponer): string {
  return `No reponer desde el ${fechaCl(m.desde)} en ${m.sucursal ?? "Toda la empresa"}: ${m.motivo}.`;
}

/** «No reponer» (bloque 4): Abasto deja de sugerirlo desde una fecha, sin borrar su historia; se deshace cuando quieras. */
export function NoReponer({ producto, marcas, sucursales, editar }: { producto: string; marcas: MarcaNoReponer[]; sucursales: Sucursal[]; editar: boolean }) {
  return (
    <section className="tarjeta mb" aria-labelledby="t-no-reponer">
      <h2 id="t-no-reponer">No reponer</h2>
      {marcas.length === 0 ? (
        <p className="sec">Abasto lo sigue reponiendo.</p>
      ) : (
        <ul className="lista-limpia">
          {marcas.map((m) => (
            <li className="fila-dato" key={m.politica_id ?? m.sucursal_id ?? "empresa"}>
              <div>
                <span>{textoMarca(m)}</span>
                {m.aviso && <div className="aviso alerta mt" role="note"><p>{m.aviso}</p></div>}
              </div>
              {editar && m.politica_id && (
                <form action={volverAReponer.bind(null, producto, m.politica_id)}>
                  <button className="btn sec2 peq" type="submit">Volver a reponer</button>
                </form>
              )}
            </li>
          ))}
        </ul>
      )}
      {editar && (
        <details className="mt">
          <summary className="btn sec2">Marcar como No reponer</summary>
          <form className="form-col mt" action={marcarNoReponer.bind(null, producto)}>
            <div className="form-grid">
              <div className="campo">
                <label htmlFor="nr-donde">¿Dónde?</label>
                <select id="nr-donde" name="sucursal_id" defaultValue="">
                  <option value="">Toda la empresa</option>
                  {sucursales.map((s) => (
                    <option key={s.id} value={s.id}>{s.nombre}</option>
                  ))}
                </select>
              </div>
              <div className="campo">
                <label htmlFor="nr-porque">¿Por qué?</label>
                <select id="nr-porque" name="motivo_codigo" defaultValue="descontinuado_proveedor">
                  <option value="descontinuado_proveedor">Descontinuado por el proveedor</option>
                  <option value="sale_de_linea">Sale de la línea</option>
                  <option value="otro">Otro</option>
                </select>
              </div>
              <div className="campo">
                <label htmlFor="nr-texto">Cuéntanos en pocas palabras</label>
                <input id="nr-texto" name="motivo_texto" type="text" maxLength={300} />
              </div>
              <div className="campo">
                <label htmlFor="nr-desde">Desde</label>
                <input id="nr-desde" name="vigente_desde" type="date" defaultValue={hoySantiago()} />
              </div>
            </div>
            <p className="sec sin-margen">Dejo de sugerirlo desde esa fecha. No borro su historia y puedes deshacerlo cuando quieras.</p>
            <button className="btn" type="submit">Guardar</button>
          </form>
        </details>
      )}
    </section>
  );
}
