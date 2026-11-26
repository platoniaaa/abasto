"use server";

// Nombre, contraseña y baja de la propia cuenta (01 RF-PLAT-006 y RF-PLAT-008). La baja pide lo mismo que exige la API: la contraseña
// escrita de nuevo o, con la segunda clave activa, su código; además una confirmación escrita. Un secreto nunca vuelve al navegador.
import { randomUUID } from "node:crypto";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { reautenticar } from "../../../lib/auth/acciones";
import { CLAVES_AUTH } from "../../../lib/auth/claves_auth.generado";
import { verificarCodigoDeLaSesion } from "../../../lib/auth/codigo_sesion";
import { borrarCookieDeSesion, cambiarContrasenaPropia, tieneContrasena, TEXTO_ESPERAR } from "../../../lib/auth/cuenta_propia";
import { sesionActual } from "../../../lib/auth/sesion";
import { type EstadoCuenta, PALABRA_ELIMINAR } from "./cuenta";

const texto = (datos: FormData, nombre: string) => String(datos.get(nombre) ?? "");

export async function cambiarNombre(_previo: EstadoCuenta, datos: FormData): Promise<EstadoCuenta> {
  const nombre = texto(datos, "nombre").trim();
  if (nombre.length < 2 || nombre.length > 80) return { error: "Tu nombre debe tener entre 2 y 80 caracteres.", nombre };
  const revision = Number(texto(datos, "revision"));
  const r = await llamarApi("/api/v1/usuarios/yo", { metodo: "PATCH", cuerpo: { nombre }, revision });
  if (!r.ok) return { error: r.error.campos?.[0]?.mensaje ?? r.error.mensaje, nombre };
  revalidatePath("/", "layout");
  return { exito: "Guardamos tu nombre.", nombre };
}

export async function cambiarContrasena(_previo: EstadoCuenta, datos: FormData): Promise<EstadoCuenta> {
  const actual = texto(datos, "contrasena_actual");
  const nueva = texto(datos, "contrasena_nueva");
  if (!actual) return { error: "Escribe tu contraseña actual." };
  if (!nueva) return { error: "Escribe tu contraseña nueva." };
  if (nueva !== texto(datos, "contrasena_repetida")) return { error: "Las dos contraseñas nuevas no coinciden." };
  const r = await cambiarContrasenaPropia(actual, nueva);
  if (!r.ok) return { error: r.error };
  if (r.entrarDeNuevo) redirect("/entrar?restablecida=1");
  return { exito: "Cambiamos tu contraseña y cerramos tus sesiones en otros equipos." };
}

const ERROR_REAUTENTICACION = {
  sin_sesion: "Tu sesión terminó. Vuelve a entrar.",
  // El mismo texto: no dice si la cuenta está bloqueada (14.8).
  contrasena_incorrecta: `Tu contraseña no es correcta. ${TEXTO_ESPERAR}`,
  bloqueada: `Tu contraseña no es correcta. ${TEXTO_ESPERAR}`,
} as const;

const TEXTO_VOLVER_A_ENTRAR = `Para confirmar que eres tú, cierra sesión, vuelve a entrar y elimina tu cuenta antes de ${CLAVES_AUTH.reautenticacion_vigencia_minutos} minutos.`;

/** La prueba de identidad de la baja: `null` si pasó (o si no tiene contraseña: ahí decide la API por la hora de ingreso). */
async function confirmarIdentidad(sesion: { authUserId: string; segundaClave: boolean }, datos: FormData): Promise<string | null> {
  if (sesion.segundaClave) {
    const codigo = await verificarCodigoDeLaSesion(texto(datos, "codigo"));
    if (codigo === null) return "Escribe el código de tu app de segunda clave.";
    return codigo.ok ? null : codigo.error;
  }
  if (!(await tieneContrasena(sesion.authUserId))) return null;
  const contrasena = texto(datos, "contrasena_baja");
  if (!contrasena) return "Escribe tu contraseña.";
  const r = await reautenticar(contrasena);
  if (r.ok || r.motivo === "sin_contrasena") return null;
  return ERROR_REAUTENTICACION[r.motivo];
}

export async function eliminarCuenta(_previo: EstadoCuenta, datos: FormData): Promise<EstadoCuenta> {
  if (texto(datos, "confirmacion").trim().toUpperCase() !== PALABRA_ELIMINAR) {
    return { error: `Para confirmar, escribe ${PALABRA_ELIMINAR} en el último campo.` };
  }
  const sesion = await sesionActual();
  if (!sesion) return { error: ERROR_REAUTENTICACION.sin_sesion };
  const error = await confirmarIdentidad(sesion, datos);
  if (error) return { error };
  const r = await llamarApi("/api/v1/usuarios/yo/eliminar", { metodo: "POST", idempotencia: randomUUID() });
  if (!r.ok) {
    const volver = r.error.codigo === "REAUTENTICACION_REQUERIDA" && r.error.detalle?.metodo !== "codigo";
    return { error: volver ? TEXTO_VOLVER_A_ENTRAR : r.error.mensaje };
  }
  await borrarCookieDeSesion();
  redirect("/entrar?cuenta=eliminada");
}
