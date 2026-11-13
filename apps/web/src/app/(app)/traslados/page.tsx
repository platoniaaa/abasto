import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { num } from "../../../lib/flujo";

type Traslado = { id: string; codigo: string; descripcion: string | null; origen: string; destino: string; cantidad: number; motivo: string; explicacion: string[] };

const MOTIVO: Record<string, string> = {
  TRASLADO_EXCESO_REACTIVO: "Se quedaría sin stock",
  TRASLADO_EXCESO_PROACTIVO: "A la bodega le sobra",
};

/** 04 RF-TRA-001: los traslados sugeridos del último cálculo (plan Pago, con bodega central). */
export default async function Traslados() {
  const r = await llamarApi<{ corrida_id: string | null; datos: Traslado[] }>("/api/v1/traslados_sugeridos");
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Traslados sugeridos</h1>
          <p className="sec">Lo que le sobra a la bodega central y le falta a una sucursal. Ya descontamos estas unidades de la compra de cada sucursal.</p>
        </div>
      </div>
      {r.datos.corrida_id === null && <p className="tarjeta">Todavía no hay un cálculo. Calcula desde Sugerencias.</p>}
      {r.datos.corrida_id !== null && r.datos.datos.length === 0 && (
        <p className="tarjeta">Este cálculo no sugiere traslados: a la bodega central no le sobra nada que a una sucursal le falte.</p>
      )}
      {r.datos.datos.length > 0 && (
        <div className="tabla-cont" role="region" aria-label="Traslados sugeridos" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th scope="col">Producto</th>
                <th scope="col">Desde</th>
                <th scope="col">Hacia</th>
                <th scope="col" className="num">Unidades</th>
                <th scope="col">Por qué</th>
              </tr>
            </thead>
            <tbody>
              {r.datos.datos.map((t) => (
                <tr key={t.id}>
                  <td className="prod">
                    <strong>{t.codigo}</strong>
                    <div className="sec">{t.descripcion}</div>
                  </td>
                  <td>{t.origen}</td>
                  <td>{t.destino}</td>
                  <td className="num">{num(t.cantidad, 0)}</td>
                  <td>
                    <span className="chip amarillo">{MOTIVO[t.motivo] ?? t.motivo}</span>
                    <div className="sec">{t.explicacion.join(" ")}</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {/* TODO(definitiva): crear el documento de traslado desde aquí (04 RF-TRA-002, `POST /api/v1/traslados/desde_sugeridos`). */}
    </>
  );
}
