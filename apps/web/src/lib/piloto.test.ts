import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "vitest";

import { AVISO_TEXTO_DE_PRUEBA } from "../legal/modelo";
import { TERMINOS } from "../legal/terminos";
import { AVISO_PILOTO_CARGA, AVISO_PILOTO_PLAN, EN_PILOTO, mensajeContratado } from "./piloto";

const fuente = (ruta: string) => readFileSync(resolve(__dirname, "../app/(app)", ruta), "utf8");

test("los dos avisos del piloto salen de la misma constante y están en sus páginas", () => {
  expect(EN_PILOTO).toBe(true);
  expect(AVISO_PILOTO_PLAN).toMatch(/no se cobra.*solo registra tu solicitud/);
  expect(AVISO_PILOTO_CARGA).toMatch(/solo datos de ejemplo/);
  expect(fuente("plan/page.tsx")).toContain("{AVISO_PILOTO_PLAN && !plan.transferencia_pendiente && ");
  expect(fuente("datos/page.tsx")).toContain("{AVISO_PILOTO_CARGA && ");
  // «Contratar» sigue en su lugar y su mensaje no dice que se contrató.
  expect(fuente("plan/page.tsx")).toMatch(/>\s*Contratar\s*</);
  expect(fuente("plan/page.tsx")).not.toContain("Contrataste");
  expect(mensajeContratado("Premium")).toBe("Registramos tu solicitud del plan Premium. En el piloto no se cobra.");
});

test("los términos dicen lo mismo que el producto", () => {
  const texto = JSON.stringify(TERMINOS);
  expect(texto).toContain("«Contratar»");
  expect(texto).toContain("solo registra tu solicitud");
  expect(texto).toContain("datos de ejemplo");
  expect(AVISO_TEXTO_DE_PRUEBA).toContain("no es para datos de clientes reales");
});
