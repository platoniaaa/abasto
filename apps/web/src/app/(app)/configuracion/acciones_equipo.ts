"use server";

// Quitar o devolver el acceso a una persona, reenviar o cancelar invitaciones y editar sucursales (01 RF-PLAT-022, RF-PLAT-032 y
// RF-PLAT-034). Las reglas (último Administrador, uno mismo, sucursal única, Encargados, pendientes y límite del plan) las aplica la
// API, que además audita cada cambio; aquí solo se pide la confirmación y se muestra su respuesta tal cual.
import { randomUUID } from "node:crypto";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { confirmarIdentidad } from "../../../lib/auth/confirmar";
import { esCodigoRegion } from "../../../lib/regiones";

const SIN_CONFIRMAR = "Marca la casilla para confirmar.";

function volver(error?: string, ok?: string): never {
  const q = error ? `?error=${encodeURIComponent(error)}` : ok ? `?ok=${encodeURIComponent(ok)}` : "";
  redirect(`/configuracion${q}`);
}

const confirmo = (datos: FormData) => datos.get("confirmo") === "si";

export async function quitarPersona(id: string, revision: number, nombre: string, datos: FormData) {
  if (!confirmo(datos)) volver(SIN_CONFIRMAR);
  // Desactiva la membresía (RF-PLAT-034): no se borra, y lo que hizo queda con su nombre.
  const r = await llamarApi(`/api/v1/membresias/${id}/desactivar`, { metodo: "POST", revision, idempotencia: randomUUID() });
  if (!r.ok) volver(r.error.mensaje);
  volver(undefined, `${nombre} ya no tiene acceso a la empresa. Lo que hizo sigue con su nombre.`);
}

export async function devolverAcceso(id: string, revision: number, nombre: string, datos: FormData) {
  // La de un Administrador pide reautenticación (RF-PLAT-034.CA4; 06 RF-SEG-012): la pantalla pide la contraseña o el código de
  // la segunda clave y se confirma antes de llamar a la API, que la vuelve a exigir. Vacío no confirma nada (la API dirá si falta).
  const identidad = await confirmarIdentidad(datos);
  if (identidad !== null) volver(identidad);
  const r = await llamarApi(`/api/v1/membresias/${id}/activar`, { metodo: "POST", revision, idempotencia: randomUUID() });
  if (!r.ok) volver(r.error.mensaje);
  volver(undefined, `${nombre} volvió a tener acceso a la empresa.`);
}

export async function reenviarInvitacion(id: string, revision: number, correo: string, datos: FormData) {
  // La de un Administrador pide reautenticación en la API (revisión 12-12-2026 #5): como al devolver el acceso, la pantalla pide la
  // contraseña o el código y se confirma antes. Vacío no confirma nada (la API dirá si falta).
  const identidad = await confirmarIdentidad(datos);
  if (identidad !== null) volver(identidad);
  // Si ya venció, la API crea una nueva (201) con el mismo resultado para quien invita (RF-PLAT-032.CA2).
  const r = await llamarApi(`/api/v1/invitaciones/${id}/reenviar`, { metodo: "POST", revision, idempotencia: randomUUID() });
  if (!r.ok) volver(r.error.mensaje);
  volver(undefined, `Reenvié la invitación a ${correo}. El enlace anterior ya no sirve.`);
}

export async function cancelarInvitacion(id: string, revision: number, correo: string, datos: FormData) {
  if (!confirmo(datos)) volver(SIN_CONFIRMAR);
  const r = await llamarApi(`/api/v1/invitaciones/${id}/revocar`, { metodo: "POST", revision, idempotencia: randomUUID() });
  if (!r.ok) volver(r.error.mensaje);
  volver(undefined, `Cancelé la invitación a ${correo}. Ese enlace ya no sirve y liberaste el cupo.`);
}

export async function editarSucursal(id: string, revision: number, datos: FormData) {
  const nombre = String(datos.get("nombre") ?? "").trim();
  if (nombre.length < 2 || nombre.length > 80) volver("El nombre de la sucursal debe tener entre 2 y 80 caracteres.");
  // Región vacía la limpia (la API acepta null); solo una de las 16 de Chile (RF-PLAT-020.CA2 y CA6).
  const region = String(datos.get("region_codigo") ?? "");
  if (region !== "" && !esCodigoRegion(region)) volver("Elige una de las regiones de Chile de la lista.");
  // El código no se cambia aquí: pide confirmación aparte y lo usan las cargas (T11-5).
  const cuerpo = { nombre, region_codigo: region === "" ? null : region, vende_al_publico: datos.get("vende_al_publico") === "si" };
  const r = await llamarApi(`/api/v1/sucursales/${id}`, { metodo: "PATCH", revision, cuerpo });
  if (!r.ok) volver(r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
  volver(undefined, "Guardé los datos de la sucursal.");
}

export async function cambiarEstadoSucursal(id: string, revision: number, activa: boolean, datos: FormData) {
  if (!activa && !confirmo(datos)) volver(SIN_CONFIRMAR);
  // Sucursal única, Encargados, documentos pendientes y límite del plan los revisa la API (RF-PLAT-022 y RF-PLAT-063).
  const r = await llamarApi(`/api/v1/sucursales/${id}`, { metodo: "PATCH", revision, cuerpo: { activa } });
  if (!r.ok) volver(r.error.mensaje);
  volver(undefined, activa ? "Activé la sucursal." : "Desactivé la sucursal. Sus datos quedan guardados.");
}
