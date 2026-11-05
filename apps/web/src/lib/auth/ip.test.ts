import { execFileSync } from "node:child_process";
import { describe, expect, it } from "vitest";

// Decisión 14.7 (corregida): Better Auth 1.7.10 nunca salta la tasa. Sin IP confiable usa el cubo compartido `no-trusted-ip`. Su
// detección de entorno se fija al importar, así que se comprueba en un proceso aparte con NODE_ENV=production (como en la nube).
const PROGRAMA = `
import { getIP } from "@better-auth/core/utils/ip";
const ip = (valor) => getIP({ headers: new Headers(valor === undefined ? {} : { "x-forwarded-for": valor }) }, {});
console.log(JSON.stringify([ip(undefined), ip("sin-ip"), ip("203.0.113.9, 198.51.100.4"), ip("203.0.113.9")]));
`;

function ipsEn(entorno: "production" | "test"): (string | null)[] {
  const salida = execFileSync(process.execPath, ["--input-type=module", "-e", PROGRAMA], {
    cwd: process.cwd(),
    encoding: "utf8",
    env: { ...process.env, NODE_ENV: entorno, TEST: "" },
  });
  return JSON.parse(salida.trim().split("\n").at(-1) as string) as (string | null)[];
}

describe("RF-SEG-017.CA1 · IP que Better Auth usa para la tasa (decisión 14.7)", () => {
  it("RF-SEG-017.CA1 · en producción, sin cabecera, con 'sin-ip' o con varios valores no hay IP (cubo compartido); con uno solo, sí", () => {
    expect(ipsEn("production")).toEqual([null, null, null, "203.0.113.9"]);
  });

  it("RF-SEG-017.CA1 · en test cae a 127.0.0.1 salvo con un solo valor válido", () => {
    expect(ipsEn("test")).toEqual(["127.0.0.1", "127.0.0.1", "127.0.0.1", "203.0.113.9"]);
  });
});
