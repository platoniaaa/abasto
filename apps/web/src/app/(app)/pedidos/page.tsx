import { randomUUID } from "node:crypto";

import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { tomarAviso } from "../../../lib/aviso_pagina";
import { num } from "../../../lib/flujo";
import { puedo } from "../../../lib/rol";
import { cambiarCalzada, resolverPedido } from "./acciones";
import { FormCalzada, FormPedido } from "./Formularios";
import { ESTADO_CALZADA, TEXTOS, estadoPedido } from "./textos";

export const metadata: Metadata = { title: "Pedidos" };

type Calzada = {
  id: string;
  revision: number;
  codigo: string;
  descripcion: string | null;
  sucursal: string;
  cantidad: number;
  referencia_cliente: string;
  necesita_para: string;
  estado: string;
  orden_numero: number | null;
  orden_compra_id: string | null;
};
type Pedido = {
  id: string;
  revision: number;
  sucursal: string;
  codigo: string | null;
  descripcion: string | null;
  texto_producto: string | null;
  cantidad: number;
  motivo: string;
  estado: string;
  respuesta: string | null;
  orden_compra_id: string | null;
  orden_numero: number | null;
};
type Producto = { id: string; codigo: string; descripcion: string | null };
type Sucursal = { id: string; nombre: string; activa: boolean };

const fechaCl = (iso: string) => iso.slice(0, 10).split("-").reverse().join("-");
const hoySantiago = () => new Date().toLocaleDateString("sv-SE", { timeZone: "America/Santiago" });

/** «Pedidos» (bloque 4): compras para clientes (calzadas) y pedidos de sucursal, la ida y vuelta Encargado ↔ Comprador. */
export default async function Pedidos({ searchParams }: { searchParams: Promise<{ pestana?: string }> }) {
  const { pestana: pedida } = await searchParams;
  const { ok, error } = await tomarAviso("/pedidos"); // lo deja la acción en una cookie, nunca la dirección
  const [puedeCalzar, puedePedir, puedeResolver] = await Promise.all([
    puedo("compras_calzadas.editar"),
    puedo("solicitudes_sucursal.crear"),
    puedo("solicitudes_sucursal.resolver"),
  ]);
  // El Encargado no crea calzadas: su pestaña de entrada es la de pedidos de sucursal.
  const pestana = pedida === "sucursal" || (!pedida && !puedeCalzar) ? "sucursal" : "calzadas";
  const [calzadas, pedidos, productos, sucursales] = await Promise.all([
    llamarApi<Calzada[]>("/api/v1/compras-calzadas"),
    llamarApi<Pedido[]>("/api/v1/solicitudes-sucursal"),
    // Los primeros para partir; el buscador del formulario busca en todo el catálogo.
    llamarApi<{ datos: Producto[] }>("/api/v1/productos?limite=50"),
    llamarApi<{ datos: Sucursal[] }>("/api/v1/sucursales"),
  ]);
  if (!calzadas.ok) return <Aviso variante="error">{calzadas.error.mensaje}</Aviso>;
  if (!pedidos.ok) return <Aviso variante="error">{pedidos.error.mensaje}</Aviso>;
  const opcionesProducto = productos.ok
    ? productos.datos.datos.map((p) => ({ id: p.id, texto: p.descripcion ? `${p.codigo} · ${p.descripcion}` : p.codigo }))
    : [];
  const opcionesSucursal = sucursales.ok ? sucursales.datos.datos.filter((s) => s.activa).map((s) => ({ id: s.id, texto: s.nombre })) : [];
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Pedidos</h1>
          <p className="sec">Compras para pedidos de clientes y lo que piden las sucursales. Abasto no envía nada al proveedor sin que una persona apruebe la orden.</p>
        </div>
      </div>
      <nav className="pestanas mb" aria-label="Tipos de pedido">
        <Link href="/pedidos?pestana=calzadas" aria-current={pestana === "calzadas" ? "page" : undefined}>Compras calzadas</Link>
        <Link href="/pedidos?pestana=sucursal" aria-current={pestana === "sucursal" ? "page" : undefined}>Pedidos de sucursal</Link>
      </nav>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {pestana === "calzadas" ? (
        <>
          {puedeCalzar && <FormCalzada clave={randomUUID()} productos={opcionesProducto} sucursales={opcionesSucursal} />}
          {calzadas.datos.length === 0 ? (
            <p className="sin-dato mt">{TEXTOS.vacioCalzadas}</p>
          ) : (
            <ul className="lista-limpia mt" aria-label="Compras calzadas">
              {calzadas.datos.map((c) => (
                <li className="tarjeta fila-dato" key={c.id}>
                  <div>
                    <strong>{c.descripcion || c.codigo}</strong> · {num(c.cantidad)} u · {c.sucursal}
                    <ul className="meta">
                      <li>{c.referencia_cliente}</li>
                      <li>Para el {fechaCl(c.necesita_para)}</li>
                      <li><span className="chip gris">{ESTADO_CALZADA[c.estado] ?? c.estado}</span></li>
                      {c.orden_compra_id && <li><Link href={`/ordenes/${c.orden_compra_id}`}>OC N° {c.orden_numero}</Link></li>}
                    </ul>
                  </div>
                  {puedeCalzar && (
                    <div className="acciones-fila">
                      {c.estado === "pendiente" && (
                        <form action={cambiarCalzada.bind(null, c.id, c.revision, "agregar-a-orden")}>
                          <button className="btn sec2 peq" type="submit">Agregar a la orden</button>
                        </form>
                      )}
                      {c.estado === "en_orden" && (
                        <form className="acciones-fila" action={cambiarCalzada.bind(null, c.id, c.revision, "entregada")}>
                          <label htmlFor={`entrega-${c.id}`}>{TEXTOS.diaEntrega}</label>
                          <input id={`entrega-${c.id}`} name="fecha_entrega" type="date" required defaultValue={hoySantiago()} max={hoySantiago()} />
                          <button className="btn sec2 peq" type="submit">Marcar entregada</button>
                        </form>
                      )}
                      {(c.estado === "pendiente" || c.estado === "en_orden") && (
                        <form action={cambiarCalzada.bind(null, c.id, c.revision, "anular")}>
                          <button className="btn fantasma peq" type="submit">Anular</button>
                        </form>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      ) : (
        <>
          {puedePedir && !puedeResolver && <FormPedido clave={randomUUID()} productos={opcionesProducto} sucursales={opcionesSucursal} />}
          {pedidos.datos.length === 0 ? (
            <p className="sin-dato mt">{puedeResolver ? TEXTOS.vacioComprador : TEXTOS.vacioEncargado}</p>
          ) : (
            <ul className="lista-limpia mt" aria-label="Pedidos de sucursal">
              {pedidos.datos.map((p) => (
                <li className="tarjeta fila-dato" key={p.id}>
                  <div>
                    <strong>{p.codigo ? p.descripcion || p.codigo : p.texto_producto}</strong> · {num(p.cantidad)} u · {p.sucursal}
                    <ul className="meta">
                      <li>{p.motivo}</li>
                      <li><span className="chip gris">{estadoPedido(p.estado, p.respuesta)}</span></li>
                      {p.orden_compra_id && <li><Link href={`/ordenes/${p.orden_compra_id}`}>OC N° {p.orden_numero}</Link></li>}
                      {!p.codigo && puedeResolver && p.estado === "pendiente" && <li><Link href="/productos/nuevo">Crear producto</Link></li>}
                    </ul>
                  </div>
                  {puedeResolver && p.estado === "pendiente" && (
                    <div className="acciones-fila">
                      <form className="acciones-fila" action={resolverPedido.bind(null, p.id, p.revision, "aceptar")}>
                        <label className="oculto-visual" htmlFor={`cant-${p.id}`}>{TEXTOS.cantidadAceptada}</label>
                        <input id={`cant-${p.id}`} name="cantidad" type="number" min={0} step="any" placeholder={num(p.cantidad)} title={TEXTOS.cantidadAceptada} />
                        <button className="btn sec2 peq" type="submit">Aceptar</button>
                      </form>
                      <form className="acciones-fila" action={resolverPedido.bind(null, p.id, p.revision, "rechazar")}>
                        <label className="oculto-visual" htmlFor={`resp-${p.id}`}>{TEXTOS.porQueNo}</label>
                        <input id={`resp-${p.id}`} name="respuesta" type="text" required maxLength={300} placeholder={TEXTOS.porQueNo} />
                        <button className="btn fantasma peq" type="submit">Rechazar</button>
                      </form>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </>
  );
}
