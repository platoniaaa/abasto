import type { Metadata } from "next";
import { ChevronLeft } from "lucide-react";
import Link from "next/link";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { clp, num } from "../../../../lib/flujo";
import { puedo } from "../../../../lib/rol";
import { aceptarFrecuencia, asociarProducto, cambiarProducto, guardarFicha, quitarProducto } from "../acciones";
import { CompletarConAbastin } from "../CompletarConAbastin";
import { DIAS, type Ficha, TEXTO_VIDA_UTIL, numeroParaCampo, textoFaltantes, textoFrecuencia } from "../ficha";

export const metadata: Metadata = { title: "Proveedor" };

function Dias({ nombre, elegidos, editar }: { nombre: string; elegidos: number[] | null; editar: boolean }) {
  return (
    <div className="acciones-fila" role="group">
      <input type="hidden" name={`${nombre}_presente`} value="1" />
      {DIAS.map(([n, texto]) => (
        <label key={n} className="check">
          <input type="checkbox" name={nombre} value={n} defaultChecked={elegidos?.includes(n) ?? false} disabled={!editar} /> {texto}
        </label>
      ))}
    </div>
  );
}

function Campo({ id, etiqueta, ayuda, children }: { id: string; etiqueta: string; ayuda?: string; children: React.ReactNode }) {
  return (
    <div className="campo">
      <label htmlFor={id}>{etiqueta}</label>
      {children}
      {ayuda && <p className="sec sin-margen">{ayuda}</p>}
    </div>
  );
}

/** La ficha del proveedor (confianza T3): datos en secciones, lo que falta, cada cuánto conviene pedir y los productos. */
export default async function FichaProveedor({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ error?: string; ok?: string }>;
}) {
  const [{ id }, { error, ok }] = await Promise.all([params, searchParams]);
  const [r, editar] = await Promise.all([llamarApi<Ficha>(`/api/v1/proveedores/${id}/ficha`), puedo("proveedores.editar")]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const f = r.datos;
  const fr = f.frecuencia;
  const textoFr = textoFrecuencia(fr, f.costo_pedir_clp);
  const guardar = guardarFicha.bind(null, f.id, f.revision);
  const necesarios = f.faltantes.filter((x) => x.importancia === "necesario");
  const utiles = f.faltantes.filter((x) => x.importancia === "util");
  return (
    <>
      <Link className="volver" href="/proveedores">
        <ChevronLeft size={20} strokeWidth={1.75} aria-hidden="true" />
        Proveedores
      </Link>
      <div className="encabezado">
        <div>
          <h1>{f.nombre}</h1>
          <ul className="meta">
            <li>Código {f.codigo}</li>
            <li>
              <span className={`chip ${f.faltantes.length === 0 ? "neutro" : "ambar"}`}>{textoFaltantes(f.faltantes.length)}</span>
            </li>
            <li>Ficha al {f.completo_pct}%</li>
          </ul>
        </div>
        {f.en_plan && editar && f.faltantes.length > 0 && <div className="der"><CompletarConAbastin id={f.id} nombre={f.nombre} /></div>}
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {f.aviso && <Aviso variante="atencion">{f.aviso}</Aviso>}
      {f.aviso_plan && <Aviso variante="info">{f.aviso_plan}</Aviso>}
      {!editar && <Aviso variante="info">Solo un Administrador puede cambiar los datos del proveedor.</Aviso>}
      {f.faltantes.length > 0 && (
        <section className="tarjeta" aria-labelledby="faltan">
          <h2 id="faltan">Lo que falta</h2>
          {necesarios.length > 0 && (
            <>
              <p className="sin-margen"><strong>Para calcular y pedir bien:</strong></p>
              <ul>{necesarios.map((x) => <li key={x.campo}>{x.texto}</li>)}</ul>
            </>
          )}
          {utiles.length > 0 && (
            <>
              <p className="sin-margen"><strong>Te sirve tenerlo:</strong></p>
              <ul>{utiles.map((x) => <li key={x.campo}>{x.texto}</li>)}</ul>
            </>
          )}
        </section>
      )}

      {f.en_plan && textoFr && (
        <section className="tarjeta" aria-labelledby="frecuencia">
          <h2 id="frecuencia">Cada cuánto conviene pedir</h2>
          <p>{textoFr}</p>
          {fr?.vida_util_limita && <p className="sec">{TEXTO_VIDA_UTIL}</p>}
          {fr && fr.revision_optima_dias_habiles !== null && (
            <>
              {editar && fr.revision_optima_dias_habiles !== fr.revision_actual_dias_habiles && (
                <form action={aceptarFrecuencia.bind(null, f.id, f.revision)}>
                  <button className="btn peq" type="submit">Usar esta frecuencia</button>
                  <p className="sec sin-margen">{fr.aviso}</p>
                </form>
              )}
              <details>
                <summary>¿Por qué?</summary>
                <p className="sec">
                  Cada pedido cuesta {clp(fr.costo_pedir_clp ?? 0)} y tener stock cuesta cada año una parte de lo que vale. Pedir seguido gasta más en pedidos; pedir espaciado deja más plata parada en bodega. La frecuencia que conviene es la que suma menos de las dos cosas. Al año le compras unos {clp(fr.valor_anual_clp)}.
                </p>
                <p className="cod">{fr.formula}</p>
                <p className="cod">{fr.formula_con_numeros}</p>
                {fr.pedidos_al_anio_optimo !== null && <p className="sec sin-margen">Serían unos {num(fr.pedidos_al_anio_optimo, 1)} pedidos al año.</p>}
              </details>
            </>
          )}
        </section>
      )}

      <form className="form-col" action={guardar}>
        <section className="tarjeta" aria-labelledby="contacto">
          <h2 id="contacto">Contacto</h2>
          <Campo id="nombre" etiqueta="Nombre del proveedor" ayuda={`El código ${f.codigo} no se cambia: con él se reconoce en tus planillas.`}>
            <input id="nombre" name="nombre" required maxLength={200} defaultValue={f.nombre} disabled={!editar} />
          </Campo>
          <Campo id="rut" etiqueta="RUT (opcional)" ayuda="Sale en las órdenes de compra que bajas para tu sistema.">
            <input id="rut" name="rut" maxLength={20} placeholder="76.123.451-K" defaultValue={f.rut ?? ""} disabled={!editar} />
          </Campo>
          <Campo id="contacto_nombre" etiqueta="Nombre de contacto">
            <input id="contacto_nombre" name="contacto_nombre" maxLength={120} defaultValue={f.contacto_nombre ?? ""} disabled={!editar} />
          </Campo>
          <Campo id="contacto_telefono" etiqueta="Teléfono">
            <input id="contacto_telefono" name="contacto_telefono" type="tel" maxLength={30} placeholder="+56 9 1234 5678" defaultValue={f.contacto_telefono ?? ""} disabled={!editar} />
          </Campo>
        </section>

        <section className="tarjeta" aria-labelledby="pedidos">
          <h2 id="pedidos">Pedidos y despacho</h2>
          <Campo id="canal_pedido" etiqueta="Por dónde le pides">
            <select id="canal_pedido" name="canal_pedido" defaultValue={f.canal_pedido} disabled={!editar}>
              <option value="correo">Correo</option>
              <option value="whatsapp">WhatsApp</option>
              <option value="portal" disabled={!f.portal_disponible && f.canal_pedido !== "portal"}>
                {f.portal_disponible ? "Portal B2B" : "Portal B2B (disponible con Premium y Corporativo)"}
              </option>
            </select>
          </Campo>
          <Campo id="correo_pedidos" etiqueta="Correo de pedidos">
            <input id="correo_pedidos" name="correo_pedidos" type="email" maxLength={254} placeholder="pedidos@proveedor.cl" defaultValue={f.correo_pedidos ?? ""} disabled={!editar} />
          </Campo>
          <Campo id="whatsapp_pedidos" etiqueta="WhatsApp de pedidos">
            <input id="whatsapp_pedidos" name="whatsapp_pedidos" type="tel" maxLength={30} placeholder="+56 9 1234 5678" defaultValue={f.whatsapp_pedidos ?? ""} disabled={!editar} />
          </Campo>
          <Campo id="portal_url" etiqueta="Portal B2B">
            <input id="portal_url" name="portal_url" type="url" maxLength={500} placeholder="https://b2b.proveedor.cl" defaultValue={f.portal_url ?? ""} disabled={!editar} />
          </Campo>
          <Campo id="plazo" etiqueta="Plazo de entrega (días corridos)" ayuda="Desde que le pides hasta que llega.">
            <input id="plazo" name="plazo_declarado_dias_corridos" type="number" min={0} max={365} defaultValue={f.plazo_declarado_dias_corridos} disabled={!editar} />
          </Campo>
          <fieldset>
            <legend>Días en que le pides</legend>
            <Dias nombre="dias_pedido" elegidos={f.dias_pedido} editar={editar} />
          </fieldset>
          <Campo id="cada" etiqueta="O cada cuántos días hábiles le pides" ayuda="Déjalo vacío si le pides los días de arriba.">
            <input id="cada" name="cada_dias_habiles" inputMode="numeric" defaultValue={numeroParaCampo(f.cada_dias_habiles)} disabled={!editar} />
          </Campo>
          <fieldset>
            <legend>Días en que despacha</legend>
            <Dias nombre="dias_despacho" elegidos={f.dias_despacho} editar={editar} />
          </fieldset>
          <Campo id="forma_envio" etiqueta="Forma de envío">
            <select id="forma_envio" name="forma_envio" defaultValue={f.forma_envio ?? ""} disabled={!editar}>
              <option value="">Sin definir</option>
              <option value="despacho">Te lo despachan</option>
              <option value="retiro">Lo vas a buscar</option>
            </select>
          </Campo>
        </section>

        <section className="tarjeta" aria-labelledby="condiciones">
          <h2 id="condiciones">Condiciones</h2>
          <Campo id="monto_minimo" etiqueta="Monto mínimo por pedido (sin IVA)" ayuda="0 si no tiene monto mínimo.">
            <input id="monto_minimo" name="monto_minimo_clp" inputMode="numeric" defaultValue={numeroParaCampo(f.monto_minimo_clp)} disabled={!editar} />
          </Campo>
          <Campo id="moq" etiqueta="Mínimo por producto (unidades)" ayuda="Vale para sus productos que no tienen uno propio.">
            <input id="moq" name="moq_defecto" inputMode="decimal" defaultValue={numeroParaCampo(f.moq_defecto)} disabled={!editar} />
          </Campo>
          <Campo id="multiplo" etiqueta="Múltiplo (unidades por caja)">
            <input id="multiplo" name="multiplo_defecto" inputMode="decimal" defaultValue={numeroParaCampo(f.multiplo_defecto)} disabled={!editar} />
          </Campo>
          <input type="hidden" name="es_importado_presente" value="1" />
          <label className="check">
            <input type="checkbox" name="es_importado" defaultChecked={f.es_importado} disabled={!editar} /> Es importado
          </label>
        </section>

        <section className="tarjeta" aria-labelledby="costo">
          <h2 id="costo">Costo de pedir</h2>
          <Campo id="costo_pedir" etiqueta="Lo que te cuesta cada pedido (opcional)" ayuda={f.ayuda_costo_pedir}>
            <input id="costo_pedir" name="costo_pedir_clp" inputMode="numeric" placeholder="Por ejemplo 15.000" defaultValue={numeroParaCampo(f.costo_pedir_clp)} disabled={!editar} />
          </Campo>
        </section>
        {editar && <div><button className="btn" type="submit">Guardar cambios</button></div>}
      </form>

      <section className="tarjeta" aria-labelledby="productos">
        <h2 id="productos">Productos que provee</h2>
        {f.productos.length === 0 && <p className="sec">Todavía no tiene productos.</p>}
        {f.productos.length > 0 && (
          <div className="tabla-cont" role="region" aria-label="Productos del proveedor" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th scope="col">Producto</th>
                  <th scope="col">Mínimo</th>
                  <th scope="col">Múltiplo</th>
                  <th scope="col">Proveedor principal</th>
                  <th scope="col"><span className="oculto-visual">Acciones</span></th>
                </tr>
              </thead>
              <tbody>
                {f.productos.map((p) => (
                  <tr key={p.producto_id}>
                    <td>
                      <span className="cod">{p.codigo}</span> {p.nombre}
                    </td>
                    {editar ? (
                      <>
                        <td colSpan={3}>
                          <form className="acciones-fila" action={cambiarProducto.bind(null, f.id, p.producto_id, p.revision)}>
                            <label className="oculto-visual" htmlFor={`moq-${p.producto_id}`}>Mínimo de {p.codigo}</label>
                            <input id={`moq-${p.producto_id}`} name="moq" inputMode="decimal" placeholder={`${num(f.moq_defecto)} (del proveedor)`} defaultValue={numeroParaCampo(p.moq)} />
                            <label className="oculto-visual" htmlFor={`mult-${p.producto_id}`}>Múltiplo de {p.codigo}</label>
                            <input id={`mult-${p.producto_id}`} name="multiplo" inputMode="decimal" placeholder={`${num(f.multiplo_defecto)} (del proveedor)`} defaultValue={numeroParaCampo(p.multiplo)} />
                            <label className="check">
                              <input type="checkbox" name="es_principal" defaultChecked={p.es_principal} disabled={p.es_principal} /> Principal
                            </label>
                            <button className="btn sec2 peq" type="submit">Guardar</button>
                          </form>
                        </td>
                        <td>
                          <form action={quitarProducto.bind(null, f.id, p.producto_id)}>
                            <button className="btn fantasma peq" type="submit">Quitar</button>
                          </form>
                        </td>
                      </>
                    ) : (
                      <>
                        <td>{p.moq === null ? `${num(f.moq_defecto)} (del proveedor)` : num(p.moq)}</td>
                        <td>{p.multiplo === null ? `${num(f.multiplo_defecto)} (del proveedor)` : num(p.multiplo)}</td>
                        <td>{p.es_principal ? "Sí" : "No"}</td>
                        <td />
                      </>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {editar && (
          <form className="acciones-fila mt" action={asociarProducto.bind(null, f.id)}>
            <label htmlFor="nuevo-producto">Agregar un producto por su código</label>
            <input id="nuevo-producto" name="codigo" required maxLength={120} placeholder="Código del producto" />
            <button className="btn sec2 peq" type="submit">Agregar</button>
          </form>
        )}
      </section>
    </>
  );
}
