import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { type Ahorro, BOTON_CALCULAR, SIN_ACTIVIDAD, SeccionAhorro, TarjetaAhorro, frase } from "./Ahorro";

const LEYENDA = "Son estimaciones de Abasto con tus datos. Tú decides qué hacer.";
const NOTA =
  "Los días sin stock y la plata parada salen de la prueba con el pasado: es una simulación con tus ventas reales. El ahorro en pedidos es a futuro, con el costo de pedir que pusiste.";

type Parte = Ahorro["partes"][number];

function parte(p: Partial<Parte> & Pick<Parte, "parte">): Parte {
  return {
    valor: null, formula: "", formula_con_numeros: "", origen: "", falta: null, texto_falta: null,
    sin_ganancia: false, texto_sin_ganancia: null, provisional: false, ...p,
  };
}

const CON_DATOS: Ahorro = {
  disponible: true,
  horas_mes: 6,
  minutos_por_producto: 2,
  minutos_por_pedido: 15,
  quiebres_evitados_dias: 28,
  inmovilizado_liberado_clp: 250000,
  costo_pedidos_ahorro_anual_clp: 150000,
  partes_sin_dato: [],
  partes: [
    parte({
      parte: "horas", valor: 6, formula: "(productos × min por producto + pedidos × min por pedido) / 60",
      formula_con_numeros: "(120 × 2 + 8 × 15) / 60 = 6 horas al mes", origen: "120 productos con sugerencia",
    }),
    parte({ parte: "quiebres", valor: 28, formula_con_numeros: "40 − 12 = 28 días", origen: "Prueba con el pasado" }),
    parte({ parte: "inmovilizado", valor: 250000, formula_con_numeros: "$900.000 − $650.000 = $250.000", origen: "Prueba" }),
    parte({ parte: "costo_pedidos", valor: 150000, formula_con_numeros: "$150.000 al año", origen: "1 proveedor" }),
  ],
  desde: "2026-07-30",
  hasta: "2026-10-30",
  leyenda: LEYENDA,
  nota: NOTA,
};

const SIN_DATOS: Ahorro = {
  ...CON_DATOS,
  horas_mes: 0,
  quiebres_evitados_dias: null,
  inmovilizado_liberado_clp: null,
  costo_pedidos_ahorro_anual_clp: null,
  partes_sin_dato: ["historia", "costo_pedir"],
  partes: [
    parte({ parte: "horas", valor: 0, formula_con_numeros: "(0 × 2 + 0 × 15) / 60 = 0 horas al mes" }),
    parte({ parte: "quiebres", falta: "historia", texto_falta: "Necesito más historia para calcular esto." }),
    parte({ parte: "inmovilizado", falta: "historia", texto_falta: "Necesito más historia para calcular esto." }),
    parte({
      parte: "costo_pedidos", falta: "costo_pedir",
      texto_falta: "Pon el costo de pedir de tus proveedores para ver este ahorro.",
    }),
  ],
  desde: null,
  hasta: null,
};

describe("Lo que habrías ahorrado", () => {
  it("muestra las cuatro partes por separado con su cómo lo calculé", () => {
    const html = renderToStaticMarkup(<TarjetaAhorro a={CON_DATOS} />);
    expect(html).toContain("Lo que habrías ahorrado");
    expect(html).toContain("Unas 6 horas al mes en revisar y pedir (calculo 2 min por producto y 15 min por pedido)");
    expect(html).toContain("28 días sin stock evitados en los últimos 3 meses");
    expect(html).toContain("$250.000 menos de plata parada en bodega, en promedio");
    expect(html).toContain("Podrías ahorrar unos $150.000 al año pidiendo cada cuánto conviene");
    expect(html).toContain("A futuro");
    expect(html.match(/¿Cómo lo calculé\?/g)).toHaveLength(4);
    expect(html).toContain("40 − 12 = 28 días");
    expect(html).toContain(LEYENDA);
    expect(html).toContain(NOTA);
    // Nunca un total: no aparece la suma de los montos.
    expect(html).not.toContain("$400.000");
  });

  it("sin datos pide lo que falta, sin montos", () => {
    const html = renderToStaticMarkup(<TarjetaAhorro a={SIN_DATOS} />);
    expect(html.match(/Necesito más historia para calcular esto\./g)).toHaveLength(2);
    expect(html).toContain("Pon el costo de pedir de tus proveedores para ver este ahorro.");
    expect(html).toContain('href="/proveedores"');
    expect(html).not.toContain("$");
    // Sin productos ni pedidos en el mes no destaca «0 horas»: dice que todavía no hay actividad.
    expect(html).toContain(SIN_ACTIVIDAD);
    expect(html).not.toContain("0 horas");
    expect(html).not.toContain("¿Cómo lo calculé?");
  });

  it("si Abasto lo habría hecho peor, lo dice", () => {
    const peor = { ...CON_DATOS, partes: [parte({ parte: "quiebres", valor: 0, sin_ganancia: true, texto_sin_ganancia: "En esto no habrías ganado." })] };
    const html = renderToStaticMarkup(<TarjetaAhorro a={peor} />);
    expect(html).toContain("0 días sin stock evitados");
    expect(html).toContain("En esto no habrías ganado.");
  });

  it("dice 1 día en singular", () => {
    expect(frase(CON_DATOS, parte({ parte: "quiebres", valor: 1 }))).toBe("1 día sin stock evitados en los últimos 3 meses");
  });

  it("en el tablero sin caché ofrece calcular, y con caché muestra la tarjeta", () => {
    const sin = renderToStaticMarkup(<SeccionAhorro r={{ ok: true, estado: 200, datos: { ...SIN_DATOS, disponible: false, partes: [] }, cabeceras: new Headers() }} calcular={false} />);
    expect(sin).toContain(BOTON_CALCULAR);
    expect(sin).toContain('href="/inicio?ahorro=calcular#t-ahorro"');
    const con = renderToStaticMarkup(<SeccionAhorro r={{ ok: true, estado: 200, datos: CON_DATOS, cabeceras: new Headers() }} calcular={false} />);
    expect(con).not.toContain(BOTON_CALCULAR);
    expect(con).toContain("28 días sin stock evitados");
  });

  it("un error solo se muestra si la persona pidió calcular", () => {
    const r = { ok: false as const, estado: 500, error: { codigo: "INTERNO", mensaje: "No pude calcular." }, cabeceras: new Headers() };
    expect(renderToStaticMarkup(<SeccionAhorro r={r} calcular={false} />)).toBe("");
    expect(renderToStaticMarkup(<SeccionAhorro r={r} calcular />)).toContain("No pude calcular.");
  });
});
