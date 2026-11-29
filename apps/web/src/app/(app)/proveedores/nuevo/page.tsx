import type { Metadata } from "next";
import { randomUUID } from "node:crypto";

import { ChevronLeft } from "lucide-react";
import Link from "next/link";

import { Aviso } from "../../../../componentes/Aviso";
import { planIncluye, puedo } from "../../../../lib/rol";
import { crearProveedor } from "../acciones";
import { FormularioProveedorNuevo } from "../FormularioProveedorNuevo";

export const metadata: Metadata = { title: "Nuevo proveedor" };

/** El mismo texto de la ficha (`TEXTO_COSTO_PEDIR` de la API). */
const AYUDA_COSTO_PEDIR =
  "Lo que te cuesta cada pedido: el flete, o lo que gastas en ir a buscarlo (bencina, tiempo, peajes). Abasto no puede calcularlo: si lo pones, te digo cada cuánto conviene pedir.";

/** Un proveedor nuevo, como una fila de la planilla de proveedores, con los datos de su ficha. */
export default async function NuevoProveedor() {
  const [editar, portal] = await Promise.all([puedo("proveedores.editar"), planIncluye("portal_b2b")]);
  return (
    <>
      <Link className="volver" href="/proveedores">
        <ChevronLeft size={20} strokeWidth={1.75} aria-hidden="true" />
        Proveedores
      </Link>
      <div className="encabezado">
        <div>
          <h1>Nuevo proveedor</h1>
          <p className="sec sin-margen">Con el código, el nombre y el plazo basta para empezar. Lo demás lo puedes completar después en su ficha.</p>
        </div>
      </div>
      {!editar && <Aviso variante="info">Solo un Administrador puede crear proveedores.</Aviso>}
      {editar && <FormularioProveedorNuevo accion={crearProveedor} clave={randomUUID()} portalDisponible={portal} ayudaCostoPedir={AYUDA_COSTO_PEDIR} />}
    </>
  );
}
