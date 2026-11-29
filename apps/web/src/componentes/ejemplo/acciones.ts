"use server";

import { llamarApi } from "../../lib/api";
import { cargarPlanilla, puedeCargarse, type ResultadoCarga, situacionDeDatos } from "../../lib/ejemplo/cargar";
import { hoyEnSantiago } from "../../lib/ejemplo/fechas";
import { generarEjemplo } from "../../lib/ejemplo/generar";
import { esPlanillaDeEjemplo, esRubroDeEjemplo } from "../../lib/ejemplo/marca";
import { planillaDeEjemplo } from "../../lib/ejemplo/planillas";
import { QUITAR_EJEMPLO_DISPONIBLE, RUTA_QUITAR_EJEMPLO, TEXTO_SIN_QUITAR } from "../../lib/ejemplo/quitar";
import { llamarApiCruda } from "../../lib/flujo";

const TEXTO_PEDIDO_MALO = "No reconocí qué ejemplo cargar. Recarga la página e inténtalo de nuevo.";

/**
 * Carga una de las cuatro planillas del ejemplo en la empresa de la sesión. El navegador las pide de a una, en orden, para
 * mostrar el avance. Antes de cada una se revisa que la empresa esté vacía o que solo tenga el ejemplo (por si se retoma una
 * carga que se cortó): nunca se carga encima de datos propios.
 */
export async function cargarPlanillaDeEjemplo(rubro: string, planilla: string): Promise<ResultadoCarga> {
  if (!esRubroDeEjemplo(rubro) || !esPlanillaDeEjemplo(planilla)) return { ok: false, mensaje: TEXTO_PEDIDO_MALO };
  const permiso = puedeCargarse(await situacionDeDatos(llamarApi), rubro);
  if (!permiso.ok) return permiso;
  const archivo = planillaDeEjemplo(generarEjemplo(rubro, hoyEnSantiago()), planilla);
  return cargarPlanilla(llamarApi, (ruta, contenido) => llamarApiCruda(ruta, { metodo: "POST", cuerpo: contenido, tipo: "application/octet-stream" }), archivo);
}

export type ResultadoQuitar = { ok: true } | { ok: false; mensaje: string };

/** Quita el ejemplo de la empresa. Apagado mientras la API no tenga la ruta (ver `lib/ejemplo/quitar.ts`). */
export async function quitarEjemplo(): Promise<ResultadoQuitar> {
  if (!QUITAR_EJEMPLO_DISPONIBLE) return { ok: false, mensaje: TEXTO_SIN_QUITAR };
  const r = await llamarApi(RUTA_QUITAR_EJEMPLO, { metodo: "POST" });
  return r.ok ? { ok: true } : { ok: false, mensaje: r.estado === 404 || r.estado === 405 ? TEXTO_SIN_QUITAR : r.error.mensaje };
}
