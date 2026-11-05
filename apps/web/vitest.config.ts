import { fileURLToPath } from "node:url";
import { configDefaults, defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    // `server-only` lanza al importarse fuera de un componente de servidor de Next.js: en Vitest es un módulo vacío (decisión 14.17).
    alias: { "server-only": fileURLToPath(new URL("./src/lib/pruebas/server-only-vacio.ts", import.meta.url)) },
  },
  test: {
    environment: "node",
    include: ["src/**/*.test.{ts,tsx}"],
    // Las pruebas que necesitan PostgreSQL corren con `npm run prueba:bd` (decisión 14.16).
    exclude: [...configDefaults.exclude, "src/**/*.bd.test.{ts,tsx}"],
    // Las pruebas de tipos (`expectTypeOf`) solo se evalúan con `vitest run --typecheck`.
    typecheck: { include: ["src/**/*.test-d.{ts,tsx}"] },
  },
});
