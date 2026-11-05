import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const SRC = fileURLToPath(new URL("../../", import.meta.url));
function archivos(carpeta: string): string[] {
  return readdirSync(carpeta).flatMap((n) => {
    const ruta = join(carpeta, n);
    return statSync(ruta).isDirectory() ? archivos(ruta) : /\.(ts|tsx)$/.test(n) ? [ruta] : [];
  });
}
const FUENTES = archivos(SRC).filter((r) => !/\.test(-d)?\.tsx?$/.test(r) && !r.includes(`${join("lib", "auth", "pruebas")}`));
const rel = (r: string) => relative(SRC, r).replaceAll("\\", "/");

describe("RF-ARQ-005.CA2 · el token para la API solo vive en el servidor", () => {
  it("RF-ARQ-005.CA2 · api.ts, servidor.ts, manejador.ts y sesion.ts empiezan con import \"server-only\"", () => {
    for (const r of ["lib/api.ts", "lib/auth/servidor.ts", "lib/auth/manejador.ts", "lib/auth/sesion.ts"]) {
      expect(readFileSync(join(SRC, r), "utf8").split(/\r?\n/).find((l) => l.startsWith("import")), r).toBe('import "server-only";');
    }
    // `acciones.ts` llega con la Tarea 14c: mientras no exista, no hay nada que comprobar.
    const acciones = join(SRC, "lib/auth/acciones.ts");
    if (existsSync(acciones)) expect(readFileSync(acciones, "utf8").startsWith('"use server";')).toBe(true);
  });

  it("RF-ARQ-005.CA2 · ningún componente de cliente importa la autenticación ni la API", () => {
    const deCliente = FUENTES.filter((r) => /^\s*["']use client["']/.test(readFileSync(r, "utf8")));
    const hallazgos = deCliente.filter((r) => /from\s+["'][^"']*(lib\/api|lib\/auth\/(servidor|manejador|sesion|reautenticacion))["']/.test(readFileSync(r, "utf8")));
    expect(hallazgos.map(rel)).toEqual([]);
  });

  it("RF-SEG-017.CA1 · las rutas con tasa solo se llaman por llamarAuth (decisión 14.5)", () => {
    const directo = /auth\.api\.(signUpEmail|signInEmail|requestPasswordReset|sendVerificationEmail|resetPassword|changePassword)\b/;
    expect(FUENTES.filter((r) => !rel(r).startsWith("lib/auth/") && directo.test(readFileSync(r, "utf8"))).map(rel)).toEqual([]);
  });

  it("RF-SEG-009.CA1 · Better Auth se configura solo en servidor.ts", () => {
    expect(FUENTES.filter((r) => /\bbetterAuth\(/.test(readFileSync(r, "utf8"))).map(rel).sort()).toEqual([
      "lib/auth/esquema.ts", "lib/auth/servidor.ts",
    ]);
    expect(FUENTES.filter((r) => /from\s+["'][^"']*lib\/auth\/esquema["']/.test(readFileSync(r, "utf8"))).map(rel)).toEqual([]);
  });
});
