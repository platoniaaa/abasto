import "server-only";

// Lo común de las pantallas de solo lectura: pedir a la API sin dejar pasar un resultado parcial y los textos de error.
import { unstable_rethrow } from "next/navigation";

import { type ErrorApi, llamarApi, type RespuestaApi } from "./api";

export const TEXTO_SIN_DATOS = "No pudimos traer los datos. Vuelve a intentarlo.";
export const TEXTO_TARDO = "La consulta tardó demasiado. Elige menos meses o una sola sucursal.";

/** Como `llamarApi`, pero una API que no responde también es un error que la pantalla muestra. */
export async function pedirDatos<T>(ruta: string): Promise<RespuestaApi<T>> {
  try {
    return await llamarApi<T>(ruta);
  } catch (error) {
    unstable_rethrow(error); // las señales propias de Next.js (redirigir, pintar en cada petición) siguen su camino
    return { ok: false, estado: 0, error: { codigo: "ERROR_INTERNO", mensaje: TEXTO_SIN_DATOS }, cabeceras: new Headers() };
  }
}

export const textoDeError = (error: ErrorApi) => (error.detalle?.motivo === "tiempo" ? TEXTO_TARDO : TEXTO_SIN_DATOS);
