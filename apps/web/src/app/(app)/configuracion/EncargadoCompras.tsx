// «Encargado de compras» (05 RF-ABA-150): el Administrador elige a quién le habla primero Abasto y, si quiere, un reemplazo.
// No es un rol ni da permisos: decide a quién van el mensaje de la mañana, las órdenes listas para enviar y los atrasos.
import { llamarApi } from "../../../lib/api";
import { CampoCodigo } from "../../CampoCodigo";
import { guardarEncargado } from "../abastin/acciones";
import { AYUDA_ENCARGADO, type Encargado, NOTA_POR_DEFECTO } from "../abastin/companero";

const ROL: Record<Encargado["candidatos"][number]["rol"], string> = { administrador: "Administrador", comprador: "Comprador" };

export function FormEncargado({ datos, accion }: { datos: Encargado; accion: (d: FormData) => void | Promise<void> }) {
  return (
    <form action={accion}>
      <div className="campo">
        <label htmlFor="encargado-principal">Encargado</label>
        <select id="encargado-principal" name="principal_id" defaultValue={datos.principal?.id ?? ""} required>
          {datos.candidatos.map((c) => (
            <option key={c.id} value={c.id}>{c.nombre} ({ROL[c.rol]})</option>
          ))}
        </select>
        {datos.por_defecto && <p className="sec">{NOTA_POR_DEFECTO}</p>}
      </div>
      <div className="campo">
        <label htmlFor="encargado-reemplazo">Reemplazo (opcional)</label>
        <select id="encargado-reemplazo" name="reemplazo_id" defaultValue={datos.reemplazo?.id ?? ""}>
          <option value="">Sin reemplazo</option>
          {datos.candidatos.map((c) => (
            <option key={c.id} value={c.id}>{c.nombre} ({ROL[c.rol]})</option>
          ))}
        </select>
      </div>
      <CampoCodigo id="codigo-encargado" ayuda="Confirma que eres tú: decide a quién le escribe Abasto (si no tienes segunda clave, basta tu sesión reciente)." />
      <button className="btn sec2" type="submit">Guardar</button>
    </form>
  );
}

export async function EncargadoCompras() {
  const r = await llamarApi<Encargado>("/api/v1/abastin/encargado");
  if (!r.ok) return null;
  return (
    <section className="tarjeta mb" id="encargado-compras" aria-labelledby="t-encargado">
      <h2 id="t-encargado">Encargado de compras</h2>
      <p className="sec">{AYUDA_ENCARGADO}</p>
      <FormEncargado datos={r.datos} accion={guardarEncargado.bind(null, r.datos.revision)} />
    </section>
  );
}
