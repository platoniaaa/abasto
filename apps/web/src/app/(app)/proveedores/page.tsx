import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { puedo } from "../../../lib/rol";
import { guardarCanal, guardarCorreo } from "../abastin/acciones";
import type { CanalPedido } from "../abastin/tipos";

type Proveedor = {
  id: string;
  codigo: string;
  nombre: string;
  plazo_dias: number;
  correo_pedidos: string | null;
  canal_pedido: CanalPedido;
  whatsapp_pedidos: string | null;
  portal_url: string | null;
  portal_disponible: boolean;
};

const CANALES: Record<CanalPedido, string> = { correo: "Correo", whatsapp: "WhatsApp", portal: "Portal B2B" };

/** Los proveedores, su canal de pedido (correo, WhatsApp o portal B2B) y su correo de pedidos (04 RF-COM-011). */
export default async function Proveedores({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [r, editar] = await Promise.all([llamarApi<Proveedor[]>("/api/v1/proveedores"), puedo("proveedores.editar")]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const sinCorreo = r.datos.filter((p) => p.canal_pedido === "correo" && !p.correo_pedidos).length;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Proveedores</h1>
          <p className="sec sin-margen">
            Elige cómo se le pide a cada proveedor. Por correo, Abastin envía cada orden aprobada con el PDF, el Excel y un enlace para que el proveedor confirme la fecha y avise cuando despache. Por WhatsApp, le manda el pedido con ese mismo enlace. Si el proveedor tiene portal B2B, Abastin te deja el archivo listo y te avisa que lo cargues. También puedes subirlo en la planilla de proveedores, en las columnas «Correo de pedidos», «Canal de pedido», «WhatsApp de pedidos» y «Portal B2B».
          </p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {sinCorreo > 0 && <Aviso variante="atencion">{sinCorreo === 1 ? "1 proveedor no tiene" : `${sinCorreo} proveedores no tienen`} correo de pedidos: sus órdenes no se pueden enviar desde Abasto.</Aviso>}
      {r.datos.length > 0 && !r.datos[0].portal_disponible && (
        <Aviso variante="info">El pedido por portal B2B es del plan Corporativo: en tu plan aparece como no disponible.</Aviso>
      )}
      {!editar && <Aviso variante="info">Solo un Administrador puede cambiar los correos de pedidos.</Aviso>}
      <div className="tabla-cont" role="region" aria-label="Proveedores" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Código</th>
              <th scope="col">Proveedor</th>
              <th scope="col" className="num">Plazo (días)</th>
              <th scope="col">Correo de pedidos</th>
              <th scope="col">Canal de pedido</th>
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
                <td>
                  {editar ? (
                    <form className="acciones-fila" action={guardarCanal.bind(null, p.id, "/proveedores")}>
                      <label className="oculto-visual" htmlFor={`canal-${p.id}`}>Canal de pedido de {p.nombre}</label>
                      <select id={`canal-${p.id}`} name="canal_pedido" defaultValue={p.canal_pedido}>
                        {Object.entries(CANALES).map(([valor, texto]) => (
                          <option key={valor} value={valor} disabled={valor === "portal" && !p.portal_disponible && p.canal_pedido !== "portal"}>
                            {valor === "portal" && !p.portal_disponible ? `${texto} (no disponible: plan Corporativo)` : texto}
                          </option>
                        ))}
                      </select>
                      <label className="oculto-visual" htmlFor={`wsp-${p.id}`}>WhatsApp de pedidos de {p.nombre}</label>
                      <input id={`wsp-${p.id}`} name="whatsapp_pedidos" type="tel" maxLength={30} placeholder="+56 9 1234 5678" defaultValue={p.whatsapp_pedidos ?? ""} />
                      <label className="oculto-visual" htmlFor={`portal-${p.id}`}>Portal B2B de {p.nombre}</label>
                      <input id={`portal-${p.id}`} name="portal_url" type="url" maxLength={500} placeholder="https://b2b.proveedor.cl" defaultValue={p.portal_url ?? ""} />
                      <button className="btn sec2 peq" type="submit">Guardar canal</button>
                    </form>
                  ) : (
                    <>
                      {CANALES[p.canal_pedido]}
                      {p.canal_pedido === "whatsapp" && p.whatsapp_pedidos ? ` · ${p.whatsapp_pedidos}` : ""}
                      {p.canal_pedido === "portal" && p.portal_url ? ` · ${p.portal_url}` : ""}
                    </>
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
