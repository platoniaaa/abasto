import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { AvisosDelPlan, type CobroMensual, rebotesSinVer, SeccionCobro } from "./Cobro";

const PENDIENTE: CobroMensual = {
  estado: "por_pagar",
  pendientes: [
    {
      id: "c1",
      periodo: "2026-12-01",
      mes: "diciembre de 2026",
      plan_codigo: "pago",
      monto_clp: 45000,
      vence_el: "2026-12-11",
      estado_mora: "por_pagar",
      referencia: "AB-1A2B3C4D",
    },
  ],
  total_clp: 45000,
  transferencia_datos: "Banco: Uno\nNúmero de cuenta: 123",
  correo_comprobante: "pagos@abasto.test",
};

test("con el cobro apagado o sin pendientes no se ve nada", () => {
  expect(renderToStaticMarkup(<SeccionCobro cobro={null} />)).toBe("");
  expect(renderToStaticMarkup(<SeccionCobro cobro={{ ...PENDIENTE, pendientes: [] }} />)).toBe("");
  expect(renderToStaticMarkup(<AvisosDelPlan cobro={null} rebotados={[]} />)).toBe("");
});

test("el cobro del mes muestra monto, referencia y datos para transferir, sin alarma si está al día", () => {
  const html = renderToStaticMarkup(<SeccionCobro cobro={PENDIENTE} />);
  expect(html).toContain("diciembre de 2026");
  expect(html).toContain("$45.000 + IVA");
  expect(html).toContain("AB-1A2B3C4D");
  expect(html).toContain("Banco: Uno");
  expect(html).not.toContain("pago atrasado");
});

test("atrasado: avisa sin amenazar los datos", () => {
  const atrasado: CobroMensual = { ...PENDIENTE, estado: "en_mora", pendientes: [{ ...PENDIENTE.pendientes[0]!, estado_mora: "en_mora" }] };
  const html = renderToStaticMarkup(<SeccionCobro cobro={atrasado} />);
  expect(html).toContain("Tienes un pago atrasado");
  expect(html).toContain("Tus datos están a salvo");
  expect(html).toContain("Atrasado");
  const franja = renderToStaticMarkup(<AvisosDelPlan cobro={{ estado: "en_mora", total_clp: 45000, mes: "diciembre de 2026", vence_el: "2026-12-11" }} rebotados={[]} />);
  expect(franja).toContain("Tienes un pago atrasado");
  expect(franja).toContain('href="/plan"');
});

test("los correos rebotados se avisan y «Entendido» oculta solo los ya vistos", () => {
  const rebotados = [
    { id: "r2", destinatario: "nuevo@abasto.test", rebote_tipo: "rebote" as const, rebotado_en: "2026-11-27T12:00:00Z" },
    { id: "r1", destinatario: "viejo@abasto.test", rebote_tipo: "queja" as const, rebotado_en: "2026-11-25T12:00:00Z" },
  ];
  const html = renderToStaticMarkup(<AvisosDelPlan cobro={null} rebotados={rebotados} ocultarRebotes={() => undefined} />);
  expect(html).toContain("No pudimos entregar un correo a nuevo@abasto.test");
  expect(html).toContain("viejo@abasto.test marcó un correo de Abasto como no deseado");
  expect(html).toContain("Entendido");
  expect(rebotesSinVer(rebotados, "2026-11-26T00:00:00Z").map((r) => r.id)).toEqual(["r2"]);
  expect(rebotesSinVer(rebotados, undefined)).toHaveLength(2);
  expect(rebotesSinVer(rebotados, "basura")).toHaveLength(2);
});
