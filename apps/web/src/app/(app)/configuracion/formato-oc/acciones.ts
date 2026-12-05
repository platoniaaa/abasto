import { redirect } from "next/navigation";

import { llamarApi } from "../../../../lib/api";
import type { Formato } from "./formato";

const RUTA = "/configuracion/formato-oc";
export const TEXTO_GUARDADO = "Formato guardado. Se usará en todas las descargas.";
const TEXTO_CONFLICTO = "Otra persona cambió este formato recién. Revisa y vuelve a guardar.";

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
