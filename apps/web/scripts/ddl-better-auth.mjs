// Compila el DDL de Better Auth con `getMigrations` de la `better-auth` que corre la web (07 RF-BD-026.CA1 y RF-BD-027.CA8).
//
// Lo corre `uv run python -m infra.local.ddl_better_auth`, que crea una base vacía y desechable, la pasa en `BD_GENERAR_URL` y
// la borra al terminar. Este guion solo compara contra esa base y escribe el SQL: nunca aplica la migración (las tablas las
// instalan las revisiones de Alembic).
//
// Uso: node scripts/ddl-better-auth.mjs <archivo de salida>
import { writeFileSync } from "node:fs";
import { registerHooks } from "node:module";

// Node 24 quita los tipos de `esquema.ts` y `campos.ts`, pero no completa la extensión de una importación relativa como hace
// Next.js (`./campos`): este gancho prueba con `.ts` cuando la ruta sin extensión no existe.
registerHooks({
  resolve(especificador, contexto, siguiente) {
    try {
      return siguiente(especificador, contexto);
    } catch (error) {
      const relativa = especificador.startsWith("./") || especificador.startsWith("../");
      if (!relativa || error?.code !== "ERR_MODULE_NOT_FOUND") throw error;
      return siguiente(`${especificador}.ts`, contexto);
    }
  },
});

const salida = process.argv[2];
if (!salida) {
  console.error("uso: node scripts/ddl-better-auth.mjs <archivo de salida>");
  process.exit(2);
}
if (!process.env.BD_GENERAR_URL) {
  console.error("falta BD_GENERAR_URL (la base vacía y desechable)");
  process.exit(2);
}

const { getMigrations } = await import("better-auth/db/migration");
const { auth } = await import("../src/lib/auth/esquema.ts");

try {
  const { compileMigrations, unsafeChanges, schemaProblems } = await getMigrations(auth.options, { throwOnUnsafe: false });
  const problemas = [...unsafeChanges, ...schemaProblems];
  if (problemas.length > 0) {
    console.error(`la base no está vacía o el esquema tiene problemas:\n${problemas.join("\n")}`);
    process.exitCode = 1;
  } else {
    writeFileSync(salida, await compileMigrations(), "utf8");
  }
} finally {
  await auth.options.database.end();
}
