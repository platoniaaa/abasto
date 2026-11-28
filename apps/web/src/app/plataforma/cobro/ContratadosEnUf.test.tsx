import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { ContratadosEnUf } from "./ContratadosEnUf";

test("sin empresas que contrataron en UF no muestra nada", () => {
  expect(renderToStaticMarkup(<ContratadosEnUf filas={[]} />)).toBe("");
});

test("muestra al fundador el precio en UF que aceptaron, con o sin IVA, junto al monto en pesos", () => {
  const html = renderToStaticMarkup(
    <ContratadosEnUf
      filas={[
        { plan_codigo: "pago", mensual_uf: 2.5, iva_incluido: false, empresas: 3 },
        { plan_codigo: "corporativo", mensual_uf: 4, iva_incluido: true, empresas: 1 },
      ]}
    />,
  );
  expect(html).toContain("se les cobra el monto en pesos de su");
  expect(html).toContain("Premium: 3 empresas a 2,5 UF + IVA al mes");
  expect(html).toContain("Corporativo: 1 empresa a 4 UF con IVA incluido al mes");
});
