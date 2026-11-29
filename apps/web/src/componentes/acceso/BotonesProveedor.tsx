import "./acceso.css";

import type { ReactNode } from "react";

import { NOMBRE_PROVEEDOR, nombresProveedores, type Proveedor, proveedoresActivos } from "../../lib/auth/proveedores";
import { obtenerAuth } from "../../lib/auth/servidor";
import { LogoProveedor } from "./LogoProveedor";

/** Los proveedores con sus claves (o simulados en local). Lo usan las pantallas que nombran a los proveedores en sus textos. */
export function proveedoresDeLaWeb(): Proveedor[] {
  return proveedoresActivos(obtenerAuth().config);
}

export interface PropiedadesBotonesProveedor {
  /** En /registro los botones dicen «Crear cuenta con…» y explican que no hace falta contraseña. */
  registro?: boolean;
  /** Los proveedores a mostrar; por defecto, los activos de la web. */
  activos?: Proveedor[];
  /** Lo que va pegado a los botones (en /registro, «Gratis para siempre, sin tarjeta»). */
  children?: ReactNode;
}

/**
 * «Crear cuenta con Google» o «Continuar con Google»: solo los proveedores con sus claves (o el simulado en local). Un proveedor que no
 * está configurado no se muestra ni se nombra; sin ninguno, no se muestra nada. Son enlaces, no formularios: el inicio va por GET a
 * /entrar/proveedor/<id> (ver ese archivo). Debajo, la regla «o con tu correo» que separa del formulario.
 */
export function BotonesProveedor({ registro = false, activos, children }: PropiedadesBotonesProveedor) {
  const lista = activos ?? proveedoresDeLaWeb();
  if (lista.length === 0) return null;
  return (
    <div className="proveedores" data-proveedores>
      <div className="proveedores__botones">
        {lista.map((p) => (
          <a key={p} className="btn proveedor" href={`/entrar/proveedor/${p}`} data-proveedor={p}>
            <LogoProveedor proveedor={p} />
            <span>{registro ? `Crear cuenta con ${NOMBRE_PROVEEDOR[p]}` : `Continuar con ${NOMBRE_PROVEEDOR[p]}`}</span>
          </a>
        ))}
      </div>
      {children}
      {registro && (
        <p className="sec sin-margen">Con {nombresProveedores(lista)} no necesitas contraseña. Antes de seguir te pedimos aceptar los términos.</p>
      )}
      <p className="separador sin-margen">o con tu correo</p>
    </div>
  );
}
