import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

import type { TestProject } from "vitest/node";

declare module "vitest" {
  export interface ProvidedContext {
    bdWebUrl: string;
  }
}

const RAIZ = fileURLToPath(new URL("../../", import.meta.url));
const MODULO = "infra.local.base_para_vitest";

function python(...argumentos: string[]): string {
  return execFileSync("uv", ["run", "--frozen", "python", "-m", MODULO, ...argumentos], {
    cwd: RAIZ,
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
    timeout: 300_000,
  });
}

/** Crea la base de la corrida y entrega solo la URL de `abasto_auth`; si no puede crearla, la corrida falla con su salida de error. */
export default function setup(project: TestProject): () => void {
  let datos: { nombre: string; BD_WEB_URL: string };
  try {
    const salida = python("crear").trim().split("\n");
    datos = JSON.parse(salida[salida.length - 1]);
  } catch (error) {
    const detalle = (error as { stderr?: string }).stderr ?? String(error);
    throw new Error(`No se pudo crear la base de las pruebas con base:\n${detalle}`);
  }
  project.provide("bdWebUrl", datos.BD_WEB_URL);
  return () => {
    python("borrar", "--base", datos.nombre);
  };
}
