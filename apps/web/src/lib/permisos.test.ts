import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "vitest";
import { puede, textoDeAccion } from "./permisos";

test("RNF-PLAT-003.CA1 · la web lee los permisos de la matriz generada", () => {
  expect(puede("empresa.editar", "administrador")).toBe(true);
  expect(puede("empresa.editar", "comprador")).toBe(false);
  expect(puede("productos.ver", "encargado_sucursal")).toBe(true);
  expect(puede("plataforma.panel", "super_admin")).toBe(true);
  expect(textoDeAccion("auditoria.ver")).toBe("ver la auditoría");
});

test("RNF-PLAT-003.CA1 · ninguna otra parte de la web compara roles", () => {
  const regla = /[!=]==?\s*["'](administrador|comprador|encargado_sucursal|soporte_lectura|soporte_escritura)["']/;
  const archivos = (dir: string): string[] => readdirSync(dir).flatMap((n) => (statSync(join(dir, n)).isDirectory() ? archivos(join(dir, n)) : [join(dir, n)]));
  const culpables = archivos("src").filter((a) => /\.(ts|tsx)$/.test(a) && !a.includes("permisos.") && !a.startsWith(join("src", "api")) && regla.test(readFileSync(a, "utf-8")));
  expect(culpables).toEqual([]);
});
