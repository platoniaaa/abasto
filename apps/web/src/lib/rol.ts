import "server-only";

// El rol de la persona en la empresa activa, para mostrar solo lo que puede hacer. La API vuelve a comprobar cada acción: esto es
// presentación, no control de acceso. `cache` evita pedir la sesión más de una vez por página.
import { cache } from "react";

import { llamarApi } from "./api";
import type { SesionApi } from "./entrada";
import { type Accion, type Actor, puede } from "./permisos";

type EmpresaActiva = NonNullable<SesionApi["empresa_activa"]> & { funciones?: Record<string, boolean> };

const empresaActiva = cache(async (): Promise<EmpresaActiva | null> => {
  const r = await llamarApi<SesionApi>("/api/v1/sesion");
  return r.ok && r.datos.empresa_activa ? (r.datos.empresa_activa as EmpresaActiva) : null;
});

export const rolActual = cache(async (): Promise<Actor | null> => {
  const empresa = await empresaActiva();
  return empresa ? (empresa.rol as Actor) : null;
});

/** Si el plan de la empresa activa enciende la función (p. ej. `envio_pedidos_proveedor`, de Premium). Solo presentación. */
export async function planIncluye(funcion: string): Promise<boolean> {
  return (await empresaActiva())?.funciones?.[funcion] === true;
}

/** Si la persona de la petición puede la acción en su empresa activa, según la matriz de la API. */
export async function puedo(accion: Accion): Promise<boolean> {
  const rol = await rolActual();
  return rol !== null && puede(accion, rol);
}
