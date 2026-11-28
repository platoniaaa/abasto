import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { type AhorroMedido, SeccionAhorroMedido, TITULO_AHORRO_MEDIDO, frase } from "./AhorroMedido";

type Parte = AhorroMedido["partes"][number];

function parte(p: Partial<Parte> & Pick<Parte, "parte" | "rotulo">): Parte {
  return {
    valor: null, formula: "", formula_con_numeros: "", origen: "", falta: null, sin_ganancia: false, es_ahorro: false,
    texto_aviso: null, estimado: false, rango: null, ...p,
  };
}

const CAUSA = "Esto compara lo que pasó; no prueba que el cambio se deba solo a Abasto.";

const MEDIDO: AhorroMedido = {
  estado: "medido",
  texto: null,
  inicio_uso: "2026-09-01",
  antes: {
    desde: "2026-07-07", hasta: "2026-08-31", disponibilidad: 0.9, tasa_quiebre: 0.1, dias_inventario: 80,
    inventario_promedio_clp: 12000000, venta_a_costo_clp: 6000000, dias_habiles: 40,
  },
  ahora: {
    desde: "2026-09-26", hasta: "2026-11-20", disponibilidad: 0.95, tasa_quiebre: 0.05, dias_inventario: 60,
    inventario_promedio_clp: 9000000, venta_a_costo_clp: 6000000, dias_habiles: 40,
  },
  cambio_disponibilidad_pp: 5,
  cambio_dias_inventario_pct: -25,
  partes: [
    parte({
      parte: "quiebres", rotulo: "en el período", valor: 20, es_ahorro: true,
      formula: "(tasa de quiebre antes − tasa de quiebre ahora) × días medidos ahora",
      formula_con_numeros: "(10% − 5%) × 400 días medidos = 20 días", origen: "Fotos de stock de 10 productos",
    }),
    parte({
      parte: "inmovilizado", rotulo: "una sola vez", valor: 3000000, es_ahorro: true,
      formula_con_numeros: "(80 − 60 días de inventario) × $150.000 de venta diaria a costo = $3.000.000",
    }),
    parte({
      parte: "costo_mantener", rotulo: "al año", valor: 750000, es_ahorro: true, estimado: true, rango: [450000, 1050000],
      formula_con_numeros: "25% × $3.000.000 = $750.000 al año",
    }),
    parte({
      parte: "horas", rotulo: "al mes", valor: 2.1, es_ahorro: true, estimado: true,
      formula_con_numeros: "(60 × 2 + 8 × 15) / 60 = 4 horas en 56 días → 2,1 horas al mes",
    }),
  ],
  supuestos: {
    pares_panel: 12, pares_con_venta: 10, pares_nuevos: 3, pares_que_salieron: 2, pares_sin_costo: 1,
    costo_mantener_anual: 0.25, costo_mantener_por_defecto: true,
    costos: "Los dos períodos se valorizan con el costo de hoy de cada producto.", minutos_por_producto: 2, minutos_por_pedido: 15,
  },
  avisos: ["Tu línea base sale de tu historia de antes del 01-09-2026.", CAUSA],
};

function html(m: AhorroMedido): string {
  return renderToStaticMarkup(<SeccionAhorroMedido m={m} />);
}

describe("Desde que compras con Abasto", () => {
  it("muestra cada parte con su rótulo y su fórmula, sin sumarlas", () => {
    const h = html(MEDIDO);
    expect(h).toContain(TITULO_AHORRO_MEDIDO);
    expect(h).toContain("20 días sin stock evitados");
    expect(h).toContain("$3.000.000 menos de plata parada");
    expect(h).toContain("Una sola vez");
    expect(h).toContain("Te ahorras unos $750.000 al año en mantener inventario");
    expect(h).toContain("Entre $450.000 y $1.050.000");
    expect(h).toContain("Unas 2,1 horas al mes en armar pedidos");
    expect(h).toContain("¿De dónde sale?");
    expect(h).toContain("(10% − 5%) × 400 días medidos = 20 días");
    expect(h).toContain(CAUSA);
    expect(h).toContain("Estimado");
  });

  it("pone la disponibilidad junto al inventario, con el cambio en pp y en %", () => {
    const h = html(MEDIDO);
    expect(h).toContain("Disponibilidad");
    expect(h).toContain("90% → 95%");
    expect(h).toContain("+5 pp");
    expect(h).toContain("80 → 60 días");
    expect(h).toContain("−25%");
  });

  it("dice los supuestos: panel, costos de hoy, fechas de los dos períodos", () => {
    const h = html(MEDIDO);
    expect(h).toContain("12 productos en los dos períodos");
    expect(h).toContain("Los dos períodos se valorizan con el costo de hoy de cada producto.");
    expect(h).toContain("07-07-2026");
    expect(h).toContain("20-11-2026");
  });

  it("si salió peor no lo llama ahorro y dice el aviso", () => {
    const peor: AhorroMedido = {
      ...MEDIDO,
      partes: [
        parte({
          parte: "quiebres", rotulo: "en el período", valor: 0, sin_ganancia: true,
          texto_aviso: "Tus días sin stock subieron: 13 días más que con tu forma de comprar de antes.",
        }),
        parte({
          parte: "inmovilizado", rotulo: "una sola vez", valor: 500000, es_ahorro: false,
          texto_aviso: "Ojo: bajó tu inventario, pero también tu disponibilidad. Parte de esta baja puede estar costándote ventas.",
        }),
        parte({ parte: "costo_mantener", rotulo: "al año", falta: "Solo lo calculo cuando bajó tu inventario sin que bajara tu disponibilidad." }),
        parte({ parte: "horas", rotulo: "al mes", valor: 0, estimado: true }),
      ],
    };
    const h = html(peor);
    expect(h).toContain("Tus días sin stock subieron: 13 días más");
    expect(h).not.toContain("sin stock evitados");
    expect(h).toContain("$500.000 menos de inventario");
    expect(h).not.toContain("menos de plata parada");
    expect(h).toContain("Ojo: bajó tu inventario");
    expect(h).toContain("Solo lo calculo cuando bajó tu inventario");
    expect(h).toContain("No aprobaste ni enviaste pedidos desde las sugerencias en este período.");
  });

  it("sin datos suficientes da el motivo y ningún número", () => {
    const sinUso: AhorroMedido = {
      estado: "sin_uso", texto: "Todavía no apruebas ni envías pedidos desde las sugerencias.", inicio_uso: null, antes: null, ahora: null,
      cambio_disponibilidad_pp: null, cambio_dias_inventario_pct: null, partes: [], supuestos: null, avisos: [],
    };
    const h = html(sinUso);
    expect(h).toContain("Todavía no apruebas ni envías pedidos desde las sugerencias.");
    expect(h).toContain('href="/sugerencias"');
    expect(h).not.toContain("$");
  });

  it("la frase de una parte sin dato es null", () => {
    expect(frase(parte({ parte: "quiebres", rotulo: "en el período", falta: "x" }))).toBeNull();
  });
});
