"use client";

import { useActionState, useEffect, useRef, useState } from "react";

import { buscarProductos, crearCalzada, pedirProducto } from "./acciones";
import { type EstadoFormulario, TEXTOS } from "./textos";

type Opcion = { id: string; texto: string };

const inicial = (clave: string): EstadoFormulario => ({ error: null, valores: {}, clave });

function Elegir({ id, etiqueta, opciones, valor, vacio }: { id: string; etiqueta: string; opciones: Opcion[]; valor?: string; vacio?: string }) {
  return (
    <div className="campo">
      <label htmlFor={id}>{etiqueta}</label>
      <select id={id} name={id} defaultValue={valor ?? (vacio !== undefined ? "" : opciones[0]?.id)} required={vacio === undefined}>
        {vacio !== undefined && <option value="">{vacio}</option>}
        {opciones.map((o) => (
          <option key={o.id} value={o.id}>{o.texto}</option>
        ))}
      </select>
    </div>
  );
}

/** El producto, buscado en todo el catálogo: la lista parte con los primeros y se filtra al escribir (código o nombre). */
export function ElegirProducto({ id, etiqueta, opciones, valor, vacio }: { id: string; etiqueta: string; opciones: Opcion[]; valor?: string; vacio?: string }) {
  const [encontrados, setEncontrados] = useState<Opcion[]>([]);
  const [busqueda, setBusqueda] = useState("");
  const pedido = useRef(0);
  useEffect(() => {
    if (!busqueda.trim()) return;
    const numero = ++pedido.current;
    const espera = setTimeout(async () => {
      const resultado = await buscarProductos(busqueda);
      if (numero === pedido.current) setEncontrados(resultado);
    }, 300);
    return () => clearTimeout(espera);
  }, [busqueda]);
  const lista = busqueda.trim() ? encontrados : opciones;
  return (
    <>
      <div className="campo">
        <label htmlFor={`${id}-buscar`}>Buscar {etiqueta.toLowerCase()}</label>
        <input id={`${id}-buscar`} type="search" placeholder="Código o nombre" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
      </div>
      <div className="campo">
        <label htmlFor={id}>{etiqueta}</label>
        <select id={id} name={id} key={lista.map((o) => o.id).join()} defaultValue={valor ?? (vacio !== undefined ? "" : lista[0]?.id)} required={vacio === undefined}>
          {vacio !== undefined && <option value="">{vacio}</option>}
          {lista.length === 0 && vacio === undefined && <option value="">No encontré productos con eso</option>}
          {lista.map((o) => (
            <option key={o.id} value={o.id}>{o.texto}</option>
          ))}
        </select>
      </div>
    </>
  );
}

/** «Compras calzadas»: comprar para el pedido confirmado de un cliente. Lo escrito no se pierde si algo falla. */
export function FormCalzada({ clave, productos, sucursales }: { clave: string; productos: Opcion[]; sucursales: Opcion[] }) {
  const [estado, accion, enviando] = useActionState(crearCalzada, inicial(clave));
  const v = estado.valores;
  return (
    <form className="tarjeta form-col" action={accion}>
      <h2>Comprar para un cliente</h2>
      <p className="aviso alerta sin-margen">{TEXTOS.advertenciaCalzada}</p>
      {estado.error && <p className="aviso error" role="alert">{estado.error}</p>}
      <input type="hidden" name="clave" value={estado.clave} />
      <div className="form-grid">
        <ElegirProducto id="producto_id" etiqueta="Producto" opciones={productos} valor={v.producto_id} />
        <Elegir id="sucursal_id" etiqueta="Sucursal" opciones={sucursales} valor={v.sucursal_id} />
        <div className="campo">
          <label htmlFor="cantidad-calzada">Cantidad</label>
          <input id="cantidad-calzada" name="cantidad" type="number" min={0} step="any" required defaultValue={v.cantidad} />
        </div>
        <div className="campo">
          <label htmlFor="referencia_cliente">{TEXTOS.referencia}</label>
          <input id="referencia_cliente" name="referencia_cliente" type="text" maxLength={120} required defaultValue={v.referencia_cliente} />
        </div>
        <div className="campo">
          <label htmlFor="necesita_para">{TEXTOS.necesitaPara}</label>
          <input id="necesita_para" name="necesita_para" type="date" required defaultValue={v.necesita_para} />
        </div>
        <div className="campo">
          <label htmlFor="nota">Nota (opcional)</label>
          <input id="nota" name="nota" type="text" maxLength={300} defaultValue={v.nota} />
        </div>
      </div>
      <button className="btn" type="submit" disabled={enviando}>{TEXTOS.guardarCalzada}</button>
    </form>
  );
}

/** «Pedir un producto»: el Encargado pide para su sucursal, del catálogo o descrito con sus palabras. */
export function FormPedido({ clave, productos, sucursales }: { clave: string; productos: Opcion[]; sucursales: Opcion[] }) {
  const [estado, accion, enviando] = useActionState(pedirProducto, inicial(clave));
  const v = estado.valores;
  return (
    <form className="tarjeta form-col" action={accion}>
      <h2>{TEXTOS.pedirProducto}</h2>
      {estado.error && <p className="aviso error" role="alert">{estado.error}</p>}
      <input type="hidden" name="clave" value={estado.clave} />
      <div className="form-grid">
        <Elegir id="sucursal_id" etiqueta="Sucursal" opciones={sucursales} valor={v.sucursal_id} />
        <ElegirProducto id="producto_id" etiqueta="Producto del catálogo" opciones={productos} valor={v.producto_id} vacio="Elige un producto" />
        <div className="campo">
          <label htmlFor="texto_producto">{TEXTOS.fueraDeCatalogo}</label>
          <input id="texto_producto" name="texto_producto" type="text" maxLength={200} defaultValue={v.texto_producto} />
        </div>
        <div className="campo">
          <label htmlFor="cantidad-pedido">Cantidad</label>
          <input id="cantidad-pedido" name="cantidad" type="number" min={0} step="any" required defaultValue={v.cantidad} />
        </div>
        <div className="campo">
          <label htmlFor="motivo-pedido">{TEXTOS.paraQue}</label>
          <input id="motivo-pedido" name="motivo" type="text" maxLength={300} required defaultValue={v.motivo} />
        </div>
      </div>
      <button className="btn" type="submit" disabled={enviando}>Pedir</button>
    </form>
  );
}
