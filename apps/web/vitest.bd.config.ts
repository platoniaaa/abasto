import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// Pruebas con PostgreSQL (`*.bd.test.ts`, decisión 14.16): `npm run prueba:bd -w apps/web`. Cada corrida crea su base
// `abasto_vitest_<hex8>`, migrada a la cabeza, y la borra al terminar (`vitest.bd.global.ts`).
export default defineConfig({
  resolve: {
    alias: { "server-only": fileURLToPath(new URL("./src/lib/pruebas/server-only-vacio.ts", import.meta.url)) },
  },
  test: {
    environment: "node",
    include: ["src/**/*.bd.test.ts"],
    globalSetup: ["./vitest.bd.global.ts"],
    fileParallelism: false,
    testTimeout: 30_000,
    hookTimeout: 60_000,
  },
});
