import { redirect } from "next/navigation";

import { llamarApi } from "../../../../lib/api";
import { type Formato, type Plantillas, formatoDelFormulario, mismoFormato, nombreRepetido, seMovio } from "./formato";

const RUTA = "/configuracion/formato-oc";
export const TEXTO_GUARDADO = "Formato guardado. Se usará en todas las descargas.";
export const TEXTO_GUARDADO_SIN_MOVER =
  "Formato guardado, pero la columna no se movió: solo se ordenan las columnas que salen en el archivo.";
const TEXTO_CONFLICTO = "Otra persona cambió este formato recién. Revisa y vuelve a guardar.";

/** Avisos sin cambios: la dirección lleva solo el código (`?info=sin_mover`) y la página pone el texto. */
export const TEXTOS_INFO = {
  sin_mover: "No se guardó nada: esa columna no sale en el archivo. Márcala en «Incluir» y guarda antes de ordenarla.",
} as const;
export type CodigoInfo = keyof typeof TEXTOS_INFO;

export function textoRepetido(nombre: string): string {
  return `Dos columnas se llaman «${nombre}». Ponle un nombre distinto a cada una para que tu sistema no las confunda.`;
}

function volver(error?: string, ok?: string): never {
  const q = error ? `?error=${encodeURIComponent(error)}` : ok ? `?ok=${encodeURIComponent(ok)}` : "";
  redirect(`${RUTA}${q}`);
}

/** Guarda el formato (o `null`: la plantilla de Chile) y vuelve a la pantalla con el resultado. */
export async function enviarFormato(revision: number, formato: Formato | null, ok: string): Promise<never> {
  const r = await llamarApi("/api/v1/empresa/formato-oc", { metodo: "PUT", cuerpo: { formato }, revision });
  if (!r.ok) volver(r.estado === 412 ? TEXTO_CONFLICTO : (r.error.campos?.[0]?.mensaje ?? r.error.mensaje));
  volver(undefined, ok);
}

/** Lo que hacen «Guardar», «Subir» y «Bajar»: revisa nombres repetidos y no dice «Formato guardado» si no cambió nada. */
export async function guardarDelFormulario(revision: number, actual: Formato, plantillas: Plantillas, datos: FormData): Promise<never> {
  const formato = formatoDelFormulario(datos, actual, plantillas);
  const repetido = nombreRepetido(formato);
  if (repetido !== null) volver(textoRepetido(repetido));
  const pidioMover = Boolean(datos.get("mover")) && formato.plantilla === actual.plantilla;
  if (pidioMover && !seMovio(datos, actual, plantillas)) {
    if (mismoFormato(formato, actual)) redirect(`${RUTA}?info=sin_mover`);
    return enviarFormato(revision, formato, TEXTO_GUARDADO_SIN_MOVER);
  }
  return enviarFormato(revision, formato, TEXTO_GUARDADO);
}
