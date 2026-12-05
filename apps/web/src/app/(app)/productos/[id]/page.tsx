import type { Metadata } from "next";
import { randomUUID } from "node:crypto";

import { ChevronLeft } from "lucide-react";
import Link from "next/link";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { tomarAviso } from "../../../../lib/aviso_pagina";
import { puedo } from "../../../../lib/rol";
import { guardarProducto } from "../acciones";
import { type Producto, type ProveedorDeLista, textoEstado, valoresDeProducto } from "../catalogo";
import { FormularioProducto } from "../FormularioProducto";
import { type MarcaNoReponer, NoReponer } from "./NoReponer";

export const metadata: Metadata = { title: "Producto" };

/** Un producto: sus datos y su proveedor principal, para cambiarlos con la revisión que vio la persona. */
export default async function FichaProducto({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { ok, plan, error } = await tomarAviso(`/productos/${id}`); // lo deja la acción en una cookie, nunca la dirección
  const [r, editar, proveedores, marcas, sucursales, marcarNoReponer] = await Promise.all([
    llamarApi<Producto>(`/api/v1/productos/${id}`),
    puedo("productos.editar"),
    llamarApi<ProveedorDeLista[]>("/api/v1/proveedores"),
    llamarApi<MarcaNoReponer[]>(`/api/v1/productos/${id}/no-reponer`),
    llamarApi<{ datos: { id: string; nombre: string; activa: boolean }[] }>("/api/v1/sucursales"),
    puedo("no_reponer.editar"),
  ]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const p = r.datos;
  return (
    <>
      <Link className="volver" href="/productos">
        <ChevronLeft size={20} strokeWidth={1.75} aria-hidden="true" />
        Productos
      </Link>
      <div className="encabezado">
        <div>
          <h1>{p.descripcion ?? p.codigo}</h1>
          <ul className="meta">
            <li>Código {p.codigo}</li>
            <li>{textoEstado(p.estado_ciclo_vida)}</li>
            <li>{p.proveedor_nombre ? `Se lo pides a ${p.proveedor_nombre}` : "Sin proveedor principal"}</li>
          </ul>
        </div>
      </div>
      {ok && (
        <div className="aviso exito" role="status">
          <p>{ok}</p>
        </div>
      )}
      {error && (
        <div className="aviso error" role="alert">
          <p>{error}</p>
        </div>
      )}
      {plan && <Aviso variante="info">{plan}</Aviso>}
      <NoReponer
        producto={p.id}
        marcas={marcas.ok && Array.isArray(marcas.datos) ? marcas.datos : []}
        sucursales={sucursales.ok && Array.isArray(sucursales.datos?.datos) ? sucursales.datos.datos.filter((s) => s.activa) : []}
        editar={marcarNoReponer}
      />
      {!editar && <Aviso variante="info">Tu rol solo puede ver los productos.</Aviso>}
      <FormularioProducto
        accion={guardarProducto.bind(null, p.id, p.revision)}
        valores={valoresDeProducto(p)}
        clave={randomUUID()}
        proveedores={proveedores.ok ? proveedores.datos.map(({ id: pid, codigo, nombre }) => ({ id: pid, codigo, nombre })) : []}
        nuevo={false}
        editar={editar}
        conProveedor={p.proveedor_id !== null}
      />
      {p.proveedor_id && (
        <p className="sec">
          Para quitarlo de un proveedor o ver los demás que lo proveen, entra a la <Link href={`/proveedores/${p.proveedor_id}`}>ficha del proveedor</Link>.
        </p>
      )}
    </>
  );
}
