import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";

import { expect, test } from "vitest";

// Gratis para siempre (decisión del fundador, 25-11-2026): ningún texto de la web habla de una prueba gratis con días. Se
// recorre `apps/web/src` sin los generados, las pruebas y las versiones legales aceptadas (`legal/versiones/*.json`, que no se
// editan). No se busca «30 días» a secas: hay usos legítimos (los últimos 30 días de Abastín, el aviso de cambios legales).
const FRASES = /prueba gratis|días gratis|prueba de 30 días|días de prueba|tu prueba|la prueba vence/i;
const RAIZ = join(__dirname, "..");

function archivos(carpeta: string): string[] {
  return readdirSync(carpeta).flatMap((nombre) => {
    const ruta = join(carpeta, nombre);
    return statSync(ruta).isDirectory() ? archivos(ruta) : [ruta];
  });
}

function revisado(ruta: string): boolean {
  const rel = relative(RAIZ, ruta).split(sep).join("/");
  if (!/\.(tsx?|json|css|md)$/.test(rel)) return false;
  if (/\.(test|dom\.test|bd\.test)\.tsx?$/.test(rel) || rel.includes(".generado.") || rel === "api/esquema.d.ts") return false;
  return !rel.startsWith("legal/versiones/");
}

test("ningún texto de la web habla de una prueba gratis con días", () => {
  const encontrados = archivos(RAIZ)
    .filter(revisado)
    .flatMap((ruta) =>
      readFileSync(ruta, "utf-8")
        .split("\n")
        .map((linea, i) => [relative(RAIZ, ruta), i + 1, linea] as const)
        .filter(([, , linea]) => FRASES.test(linea)),
    )
    .map(([ruta, n, linea]) => `${ruta}:${n}: ${linea.trim().slice(0, 120)}`);
  expect(encontrados).toEqual([]);
});
