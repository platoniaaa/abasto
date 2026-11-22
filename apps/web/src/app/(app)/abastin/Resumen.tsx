import Link from "next/link";

import { llamarApi } from "../../../lib/api";
import { clp } from "../../../lib/flujo";
import { puedo } from "../../../lib/rol";

import { aprobar, revisarAhora } from "./acciones";
import { type Bandeja, esperaAprobacion } from "./tipos";

/** «Abastín te trae» en Inicio: el resumen, cada OC lista con su botón y lo atrasado. El detalle está en /abastin. */
export async function AbastinPropone() {
  const [r, aprobarOc, editar] = await Promise.all([
    llamarApi<Bandeja>("/api/v1/abastin/propuestas"),
    puedo("ordenes_compra.aprobar"),
    puedo("ordenes_compra.editar"),
  ]);
  if (!r.ok) return null;
  const b = r.datos;
  const listas = b.propuestas.filter(esperaAprobacion);
  const atrasadas = b.seguimiento.filter((s) => s.tipo === "atrasada");
  const llegan = b.seguimiento.filter((s) => s.tipo === "llega_hoy");
  return (
    <section className="tarjeta destacada mb" aria-labelledby="t-abastin-propone">
      <div className="encabezado">
        <div>
          <h2 id="t-abastin-propone">Abastín te trae</h2>
          <p className="sin-margen">{b.resumen}</p>
        </div>
        <div className="der">
          {editar && (
            <form action={revisarAhora.bind(null, "/inicio")}>
              <button className="btn sec2 peq" type="submit">Revisar ahora</button>
            </form>
          )}
          <Link className="btn sec2 peq" href="/abastin">Ver la bandeja</Link>
        </div>
      </div>
      {listas.length > 0 && (
        <ul className="lista-limpia mt">
          {listas.slice(0, 5).map((p) => (
            <li className="fila-dato" key={p.id}>
              <div>
                <strong>OC N° {p.numero}</strong> · {p.proveedor} · {clp(p.monto_total_clp)}
                <div className="sec">
                  {p.lineas.length} {p.lineas.length === 1 ? "producto" : "productos"} · {p.correo_pedidos ? `se envía a ${p.correo_pedidos}` : "falta el correo del proveedor"}
                </div>
              </div>
              <div className="acciones">
                <Link className="btn fantasma peq" href="/abastin">Revisar</Link>
                {aprobarOc && (
                  <form action={aprobar.bind(null, p.id)}>
                    <button className="btn peq" type="submit">Dale</button>
                  </form>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      {atrasadas.length > 0 && (
        <div className="aviso error mt" role="status">
          <p>
            {atrasadas.length === 1 ? `La OC N° ${atrasadas[0].numero} a ${atrasadas[0].proveedor} está atrasada.` : `${atrasadas.length} órdenes están atrasadas.`}{" "}
            Te dejé listo el correo de seguimiento. <Link href="/abastin#t-seguimiento">Revisarlo</Link>
          </p>
        </div>
      )}
      {llegan.length > 0 && (
        <p className="sec sin-margen mt">
          Hoy debería llegar {llegan.map((s) => `la OC N° ${s.numero}`).join(", ")}: cuando llegue, registra la recepción.
        </p>
      )}
    </section>
  );
}
