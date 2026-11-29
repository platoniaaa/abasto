import "server-only";

import type { OpcionesLlamada, RespuestaApi } from "../../../lib/api";
import type { Presupuesto } from "../../../lib/plazo";

// Guardar una respuesta del arranque (05 §3.2) con los endpoints de siempre. Lo usan la bienvenida, «Afinar las sugerencias» en
// Configuración y el alta de la empresa, que llama con la cookie recién emitida al abrir la empresa: por eso quien llama elige cómo.

export type Valor = Record<string, string | number>;

/** Cómo se llama a la API: con la cookie de la petición (`llamarApi`) o con una recién emitida (`llamarApiConCookie`). */
export type Llamar = <T>(ruta: string, opciones?: OpcionesLlamada) => Promise<RespuestaApi<T>>;

/** Las respuestas que además van a la ficha de la empresa: OB01 (nombre, RUT y rubro) y OB05 (sistema de ventas). */
export const VAN_A_LA_EMPRESA: ReadonlySet<string> = new Set(["OB01", "OB05"]);

/** Con plazo, cada llamada pide lo que queda del mismo; sin plazo, espera lo que dure la función (como siempre en la app). */
const conPlazo = (opciones: OpcionesLlamada, plazo?: Presupuesto): OpcionesLlamada => (plazo ? { ...opciones, plazoMs: plazo() } : opciones);

/** Cambia la ficha de la empresa. Devuelve el error para mostrarlo, o `null`. */
export async function aplicarAEmpresa(llamar: Llamar, cambios: Valor, plazo?: Presupuesto): Promise<string | null> {
  const empresa = await llamar<{ revision: number }>("/api/v1/empresa", conPlazo({}, plazo));
  if (!empresa.ok) return empresa.error.mensaje;
  const r = await llamar("/api/v1/empresa", conPlazo({ metodo: "PATCH", cuerpo: cambios, revision: empresa.datos.revision }, plazo));
  return r.ok ? null : (r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
}

/** Deja la respuesta en el arranque. Devuelve el error para mostrarlo, o `null`. */
export async function guardarEnArranque(llamar: Llamar, codigo: string, valor: Valor, plazo?: Presupuesto): Promise<string | null> {
  const actual = await llamar<{ revision: number }>("/api/v1/onboarding", conPlazo({}, plazo));
  if (!actual.ok) return actual.error.mensaje;
  const r = await llamar("/api/v1/onboarding/respuestas", conPlazo({ metodo: "PUT", cuerpo: { codigo, valor }, revision: actual.datos.revision }, plazo));
  return r.ok ? null : r.error.mensaje;
}

/** Una respuesta confirmada: a la ficha de la empresa si le toca, y al arranque. */
export async function guardarRespuesta(llamar: Llamar, codigo: string, valor: Valor, plazo?: Presupuesto): Promise<string | null> {
  const fallo = VAN_A_LA_EMPRESA.has(codigo) ? await aplicarAEmpresa(llamar, valor, plazo) : null;
  return fallo ?? (await guardarEnArranque(llamar, codigo, valor, plazo));
}
