import "server-only";

import { readdir, readFile } from "node:fs/promises";
import { join } from "node:path";

import { leerConfiguracionCorreo } from "../correo";

// Solo ambiente local: lee los `.json` del buzón de archivos (ABASTO_BUZON_DIR) para mostrar en pantalla los enlaces de los
// correos de cuenta, aunque el proceso se haya reiniciado y el enlace en memoria se haya perdido. Fuera de `local` no lee nada.
// TODO(definitiva): sale cuando exista el correo real.
export type CorreoDelBuzon = { creadoEn: string; tipo: string; destinatario: string; asunto: string; enlaces: string[] };

type Entorno = Record<string, string | undefined>;

export const esAmbienteLocal = (entorno: Entorno = process.env) => entorno.ABASTO_AMBIENTE?.trim() === "local";

/** Los últimos `limite` correos del buzón, del más nuevo al más viejo. `[]` fuera de local o si la carpeta no existe. */
export async function correosDelBuzon(limite = 50, entorno: Entorno = process.env): Promise<CorreoDelBuzon[]> {
  if (!esAmbienteLocal(entorno)) return [];
  const carpeta = leerConfiguracionCorreo(entorno).carpetaBuzon;
  let nombres: string[];
  try {
    nombres = (await readdir(carpeta)).filter((n) => n.endsWith(".json")).sort().reverse().slice(0, limite);
  } catch {
    return [];
  }
  const correos: CorreoDelBuzon[] = [];
  for (const nombre of nombres) {
    try {
      const r = JSON.parse(await readFile(join(carpeta, nombre), "utf8")) as Record<string, unknown>;
      correos.push({
        creadoEn: String(r.creado_en ?? ""),
        tipo: String(r.tipo ?? ""),
        destinatario: String(r.destinatario ?? ""),
        asunto: String(r.asunto ?? ""),
        enlaces: Array.isArray(r.enlaces) ? r.enlaces.map(String) : [],
      });
    } catch {
      // un archivo a medias o ajeno no rompe la lista
    }
  }
  return correos;
}

/** El enlace del último correo de `tipo` (plantilla) para `correo` en el buzón, o `null`. Solo en local. */
export async function ultimoEnlaceDelBuzon(correo: string, tipo = "verificacion", entorno: Entorno = process.env): Promise<string | null> {
  const buscado = correo.trim().toLowerCase();
  const hallado = (await correosDelBuzon(500, entorno)).find((c) => c.tipo === tipo && c.destinatario === buscado && c.enlaces.length > 0);
  return hallado?.enlaces[0] ?? null;
}
