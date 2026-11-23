// La web lee los permisos de la matriz única de la API (`abasto_api/permisos.py`), exportada a `permisos.generado.json`
// (01 RNF-PLAT-003.CA1, D24). Este es el único archivo de la web que lee esa matriz: ninguna otra parte compara roles.
import generado from "./permisos.generado.json";

export type Accion = keyof typeof generado.matriz;
export type Actor = (typeof generado.actores)[number];

const matriz: Readonly<Record<string, readonly string[]>> = generado.matriz;
const textos: Readonly<Record<string, string>> = generado.textos;

/** Si el actor puede hacer la acción, según la matriz de la API. */
export function puede(accion: Accion, actor: Actor): boolean {
  return matriz[accion]?.includes(actor) ?? false;
}

/** La acción en palabras de la persona, para "No tienes permiso para <acción>." */
export function textoDeAccion(accion: Accion): string {
  return textos[accion] ?? accion;
}

/** El Encargado es el único rol con sucursales asignadas (00 §9): las invitaciones y los cambios de rol se las piden. */
export function rolConSucursales(rol: string): boolean {
  return rol === "encargado_sucursal";
}

/** Dar o quitar el rol Administrador pide reautenticación (T12-3); la pantalla del equipo no lo ofrece todavía. */
export function esRolAdministrador(rol: string): boolean {
  return rol === "administrador";
}
