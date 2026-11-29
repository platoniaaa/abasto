import type { Metadata } from "next";
import { randomUUID } from "node:crypto";

import { ChevronLeft } from "lucide-react";
import Link from "next/link";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { puedo } from "../../../../lib/rol";
import { crearProducto } from "../acciones";
import { type ProveedorDeLista, valoresDeProducto } from "../catalogo";
import { FormularioProducto } from "../FormularioProducto";

export const metadata: Metadata = { title: "Nuevo producto" };

/** Un producto nuevo, como una fila de la planilla de productos. */
export default async function NuevoProducto() {
  const [editar, r] = await Promise.all([puedo("productos.editar"), llamarApi<ProveedorDeLista[]>("/api/v1/proveedores")]);
  return (
    <>
      <Link className="volver" href="/productos">
        <ChevronLeft size={20} strokeWidth={1.75} aria-hidden="true" />
        Productos
      </Link>
      <div className="encabezado">
        <div>
          <h1>Nuevo producto</h1>
          <p className="sec sin-margen">Con el código, la descripción y el costo basta para empezar. Lo demás lo puedes completar después.</p>
        </div>
      </div>
      {!editar && <Aviso variante="info">Tu rol no puede crear productos. Pídeselo a un Administrador o a quien compra.</Aviso>}
      {editar && (
        <FormularioProducto
          accion={crearProducto}
          valores={valoresDeProducto(null)}
          clave={randomUUID()}
          proveedores={r.ok ? r.datos.map(({ id, codigo, nombre }) => ({ id, codigo, nombre })) : []}
          nuevo
          editar
          conProveedor={false}
        />
      )}
    </>
  );
}
