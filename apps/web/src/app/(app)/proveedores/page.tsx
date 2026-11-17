import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { puedo } from "../../../lib/rol";
import { guardarCorreo } from "../abastin/acciones";

type Proveedor = { id: string; codigo: string; nombre: string; plazo_dias: number; correo_pedidos: string | null };

/** Los proveedores y su correo de pedidos: el único destinatario de las OC que Abastin envía (04 RF-COM-011). */
export default async function Proveedores({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [r, editar] = await Promise.all([llamarApi<Proveedor[]>("/api/v1/proveedores"), puedo("proveedores.editar")]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const sinCorreo = r.datos.filter((p) => !p.correo_pedidos).length;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Proveedores</h1>
          <p className="sec sin-margen">
            A este correo Abastin envía cada orden aprobada, con el PDF y el Excel. También puedes subirlo en la planilla de proveedores, en la columna «Correo de pedidos».
          </p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {sinCorreo > 0 && <Aviso variante="atencion">{sinCorreo === 1 ? "1 proveedor no tiene" : `${sinCorreo} proveedores no tienen`} correo de pedidos: sus órdenes no se pueden enviar desde Abasto.</Aviso>}
      {!editar && <Aviso variante="info">Solo un Administrador puede cambiar los correos de pedidos.</Aviso>}
      <div className="tabla-cont" role="region" aria-label="Proveedores" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Código</th>
              <th scope="col">Proveedor</th>
              <th scope="col" className="num">Plazo (días)</th>
              <th scope="col">Correo de pedidos</th>
            </tr>
          </thead>
          <tbody>
            {r.datos.map((p) => (
              <tr key={p.id}>
                <td className="cod">{p.codigo}</td>
                <td>{p.nombre}</td>
                <td className="num">{p.plazo_dias}</td>
                <td>
                  {editar ? (
                    <form className="acciones-fila" action={guardarCorreo.bind(null, p.id, "/proveedores")}>
                      <label className="oculto-visual" htmlFor={`correo-${p.id}`}>Correo de pedidos de {p.nombre}</label>
                      <input id={`correo-${p.id}`} name="correo_pedidos" type="email" maxLength={254} placeholder="pedidos@proveedor.cl" defaultValue={p.correo_pedidos ?? ""} />
                      <button className="btn sec2 peq" type="submit">Guardar</button>
                    </form>
                  ) : (
                    (p.correo_pedidos ?? "Sin correo")
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
