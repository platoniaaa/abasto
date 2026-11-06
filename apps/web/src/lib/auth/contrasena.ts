// Reglas de la contraseña (06 RF-SEG-013.CA1; decisión 14.10 del plan B1): un solo módulo para el registro, el cambio y el
// restablecimiento. Sin reglas de composición: solo largo y "no igual al correo".
import { CLAVES_AUTH } from "./claves_auth.generado";

export const LARGO_MAX_CONTRASENA = 128;

export type ProblemaDeContrasena = "PASSWORD_TOO_SHORT" | "PASSWORD_TOO_LONG" | "PASSWORD_IGUAL_AL_CORREO";

/** Los códigos con los que los ganchos de Better Auth rechazan una contraseña; `traducirRespuestaAuth` los conoce. */
export const CODIGOS_PROBLEMA_DE_CONTRASENA: readonly ProblemaDeContrasena[] = [
  "PASSWORD_TOO_SHORT",
  "PASSWORD_TOO_LONG",
  "PASSWORD_IGUAL_AL_CORREO",
];

export function mensajeContrasena(): string {
  return `Tu contraseña debe tener al menos ${CLAVES_AUTH.contrasena_largo_min} caracteres y no puede ser tu correo.`;
}

export function mensajeContrasenaLarga(): string {
  return `Tu contraseña puede tener hasta ${LARGO_MAX_CONTRASENA} caracteres.`;
}

const comparable = (texto: string) => texto.trim().toLowerCase();

export function codigoProblemaDeContrasena(contrasena: string, correo: string): ProblemaDeContrasena | null {
  if (contrasena.length > LARGO_MAX_CONTRASENA) return "PASSWORD_TOO_LONG";
  if (contrasena.length < CLAVES_AUTH.contrasena_largo_min) return "PASSWORD_TOO_SHORT";
  if (comparable(contrasena) === comparable(correo)) return "PASSWORD_IGUAL_AL_CORREO";
  return null;
}

export function mensajeDelProblema(codigo: ProblemaDeContrasena): string {
  return codigo === "PASSWORD_TOO_LONG" ? mensajeContrasenaLarga() : mensajeContrasena();
}

/** El mensaje para la persona, o `null` si la contraseña sirve. */
export function problemaDeContrasena(contrasena: string, correo: string): string | null {
  const codigo = codigoProblemaDeContrasena(contrasena, correo);
  return codigo === null ? null : mensajeDelProblema(codigo);
}
