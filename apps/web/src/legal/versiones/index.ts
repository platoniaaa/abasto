// El texto de cada versión publicada, para probar qué aceptó cada persona (`usuario.terminos_version`, 01 RF-PLAT-007). Una versión
// guardada no se edita nunca: si cambia el texto, se publica otra.
import { createHash } from "node:crypto";

import type { DocumentoLegal } from "../modelo";
import uno from "./1.json";
import dos from "./2.json";

export type TextoDeVersion = {
  version: string;
  vigente_desde: string;
  aviso: string;
  /** Qué cambió respecto de la anterior; la primera no lo trae. */
  cambios?: string;
  documentos: Record<"terminos" | "privacidad" | "subencargados", DocumentoLegal>;
};

export const VERSIONES = { "1": uno, "2": dos } as unknown as Readonly<Record<string, TextoDeVersion>>;

export const VERSIONES_ANTERIORES: readonly string[] = Object.keys(VERSIONES).slice(0, -1);

/** SHA-256 del texto de cada versión (`huellaDe`). */
export const HUELLAS: Readonly<Record<string, string>> = {
  "1": "f2f67b072e3dbd5ddf0d77b37175d004d1d56e079ea9f5734e33dcad78bb4883",
  "2": "cf1451bf093e8e2dbe8c61dda2f079ab2ab8ccaf2fe83c6e4fe2e6939bbdac89",
};

export function huellaDe(texto: TextoDeVersion): string {
  return createHash("sha256").update(JSON.stringify(texto)).digest("hex");
}
