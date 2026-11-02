import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "node",
    include: ["src/**/*.test.{ts,tsx}"],
    // Las pruebas de tipos (`expectTypeOf`) solo se evalúan con `vitest run --typecheck`.
    typecheck: { include: ["src/**/*.test-d.{ts,tsx}"] },
  },
});
