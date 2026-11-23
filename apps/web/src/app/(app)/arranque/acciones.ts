"use server";

import { randomUUID } from "node:crypto";

import { llamarApi } from "../../../lib/api";

type Valor = Record<string, string | number>;

/** Lo que va a la ficha de la empresa, además de quedar en las respuestas del arranque. */
async function aplicarAEmpresa(cambios: Record<string, string | number>): Promise<string | null> {
  const empresa = await llamarApi<{ revision: number }>("/api/v1/empresa");
  if (!empresa.ok) return empresa.error.mensaje;
  const r = await llamarApi("/api/v1/empresa", { metodo: "PATCH", cuerpo: cambios, revision: empresa.datos.revision });
  return r.ok ? null : (r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
}

/** La persona confirmó esta respuesta. Devuelve el error para mostrarlo, o `null`. */
export async function confirmar(codigo: string, valor: Valor): Promise<string | null> {
  const fallo = codigo === "OB01" || codigo === "OB05" ? await aplicarAEmpresa(valor) : null;
  if (fallo) return fallo;
  const actual = await llamarApi<{ revision: number }>("/api/v1/onboarding");
  if (!actual.ok) return actual.error.mensaje;
  const r = await llamarApi("/api/v1/onboarding/respuestas", { metodo: "PUT", cuerpo: { codigo, valor }, revision: actual.datos.revision });
  return r.ok ? null : r.error.mensaje;
}

export async function terminar(omitir: boolean): Promise<void> {
  if (!omitir) {
    await llamarApi("/api/v1/onboarding/completar", { metodo: "POST" });
    return;
  }
  const actual = await llamarApi<{ revision: number }>("/api/v1/onboarding");
  if (actual.ok) await llamarApi("/api/v1/onboarding/omitir", { metodo: "POST", revision: actual.datos.revision, idempotencia: randomUUID() });
}
