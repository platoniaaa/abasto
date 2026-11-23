import type { ErrorApi } from "./errores_api";

export interface EstadoFormulario {
  error: ErrorApi | null;
  exito: string | null;
  valores: Record<string, string>;
}

export const ESTADO_INICIAL: EstadoFormulario = { error: null, exito: null, valores: {} };

/** Los campos que nunca vuelven al navegador: contraseñas y tokens. */
const CAMPOS_SECRETOS = /^(contrasena|token)/;

export function valoresVisibles(datos: FormData): Record<string, string> {
  const valores: Record<string, string> = {};
  for (const [nombre, valor] of datos.entries()) {
    if (typeof valor === "string" && !CAMPOS_SECRETOS.test(nombre)) valores[nombre] = valor;
  }
  return valores;
}

export function estadoDeError(error: ErrorApi, datos: FormData): EstadoFormulario {
  return { error, exito: null, valores: valoresVisibles(datos) };
}

export function estadoDeExito(mensaje: string): EstadoFormulario {
  return { error: null, exito: mensaje, valores: {} };
}
