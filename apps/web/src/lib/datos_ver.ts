import "server-only";

// Lo común de las pantallas de solo lectura: pedir a la API sin dejar pasar un resultado parcial y los textos de error.
import { unstable_rethrow } from "next/navigation";

import { type ErrorApi, llamarApi, type RespuestaApi } from "./api";

export const TEXTO_SIN_DATOS =
  "No pudimos traer los datos. Vuelve a intentarlo.";
export const TEXTO_TARDO =
  "La consulta tardó demasiado. Elige menos meses o una sola sucursal.";

/** Como `llamarApi`, pero una API que no responde también es un error que la pantalla muestra. */
export async function pedirDatos<T>(ruta: string): Promise<RespuestaApi<T>> {
  try {
    return await llamarApi<T>(ruta);
  } catch (error) {
    unstable_rethrow(error); // las señales propias de Next.js (redirigir, pintar en cada petición) siguen su camino
    return {
      ok: false,
      estado: 0,
      error: { codigo: "ERROR_INTERNO", mensaje: TEXTO_SIN_DATOS },
      cabeceras: new Headers(),
    };
  }
}

const PERIODO = new Set([
  "mes_desde",
  "mes_hasta",
  "fecha_desde",
  "fecha_hasta",
]);

/** El texto de un error de la API: un período mal pedido dice qué arreglar (más de 12 meses, al revés o mal escrito). */
export function textoDeError(error: ErrorApi): string {
  if (error.detalle?.motivo === "tiempo") return TEXTO_TARDO;
  const campo =
    error.codigo === "VALIDACION"
      ? error.campos?.find((c) => PERIODO.has(c.campo))
      : undefined;
  if (campo?.codigo === "FORMATO_INVALIDO")
    return "Revisa el período: una fecha está mal escrita.";
  if (campo?.codigo === "FUERA_DE_RANGO") {
    return campo.campo.startsWith("mes_")
      ? "Elige de 1 a 12 meses, con «Desde mes» igual o anterior a «Hasta mes»."
      : "La fecha «Desde» no puede ser posterior a «Hasta».";
  }
  return TEXTO_SIN_DATOS;
}
