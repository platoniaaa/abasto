// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { type Ahorro, BOTON_CALCULAR, COMO_SE_CALCULA, NOMBRE_PARTE, SIN_ACTIVIDAD, SeccionAhorro, TarjetaAhorro, frase } from "./Ahorro";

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

const dibujar = (html: string) => new DOMParser().parseFromString(html, "text/html");
const partes = (html: string) =>
  [...dibujar(html).querySelectorAll(".ahorro-parte")].map((li) => ({
    numero: li.querySelector(".ahorro-parte__numero")?.textContent ?? null,
    texto: li.querySelector(".ahorro-parte__texto")?.textContent ?? null,
    nombre: li.querySelector(".ahorro-parte__nombre")?.textContent ?? null,
    falta: li.querySelector(".ahorro-parte__falta")?.textContent ?? null,
  }));

describe("Lo que habrías ahorrado", () => {
  it("muestra las cuatro partes por separado: el número grande, la frase que lo explica y «¿Cómo se calcula?»", () => {
    const html = renderToStaticMarkup(<TarjetaAhorro a={CON_DATOS} />);
    expect(html).toContain("Lo que habrías ahorrado");
    // Primero lo que más le duele al dueño: los quiebres y la plata parada; después las horas y, aparte, lo de a futuro.
    expect(partes(html)).toEqual([
      { numero: "28 días", texto: "sin stock evitados en los últimos 3 meses", nombre: null, falta: null },
      { numero: "$250.000", texto: "menos de plata parada en bodega, en promedio", nombre: null, falta: null },
      { numero: "6 horas", texto: "al mes en revisar y pedir", nombre: null, falta: null },
      { numero: "$150.000 al año", texto: "que podrías ahorrar pidiendo cada cuánto conviene", nombre: null, falta: null },
    ]);
    expect(html).toContain("A futuro");
    expect(html.match(/¿Cómo se calcula?/g)).toHaveLength(4);
    // El detalle va plegado, en palabras y con los números del motor.
    const detalle = dibujar(html).querySelector(".ahorro-parte details.ayuda");
    expect(detalle?.querySelector("summary")?.textContent).toBe(COMO_SE_CALCULA);
    expect(detalle?.textContent).toContain("40 − 12 = 28 días");
    expect(detalle?.textContent).toContain("Prueba con el pasado.");
    expect(html).toContain(LEYENDA);
    expect(html).toContain(NOTA);
    // Sin fórmulas ni código a la vista: la fórmula abstracta no se muestra y no hay <code>.
    expect(html).not.toContain("<code");
    expect(html).not.toContain("min por producto");
    // Nunca un total: no aparece la suma de los montos.
    expect(html).not.toContain("$400.000");
  });

  it("sin datos dice a qué cifra le falta qué, sin montos", () => {
    const html = renderToStaticMarkup(<TarjetaAhorro a={SIN_DATOS} />);
    expect(partes(html)).toEqual([
      { numero: null, texto: null, nombre: NOMBRE_PARTE.quiebres, falta: "Necesito más historia para calcular esto." },
      { numero: null, texto: null, nombre: NOMBRE_PARTE.inmovilizado, falta: "Necesito más historia para calcular esto." },
      { numero: null, texto: null, nombre: NOMBRE_PARTE.horas, falta: SIN_ACTIVIDAD },
      { numero: null, texto: null, nombre: NOMBRE_PARTE.costo_pedidos, falta: "Pon el costo de pedir de tus proveedores para ver este ahorro. Ir a Proveedores" },
    ]);
    expect(html).toContain('href="/proveedores"');
    expect(html).not.toContain("$");
    // Sin productos ni pedidos en el mes no destaca «0 horas»: dice que todavía no hay actividad.
    expect(html).not.toContain("0 horas");
    expect(html).not.toContain(COMO_SE_CALCULA);
  });

  it("si Abasto lo habría hecho peor, lo dice", () => {
    const peor = { ...CON_DATOS, partes: [parte({ parte: "quiebres", valor: 0, sin_ganancia: true, texto_sin_ganancia: "En esto no habrías ganado." })] };
    const html = renderToStaticMarkup(<TarjetaAhorro a={peor} />);
    expect(partes(html)[0]?.numero).toBe("0 días");
    expect(html).toContain("En esto no habrías ganado.");
  });

  it("dice 1 día en singular", () => {
    expect(frase(parte({ parte: "quiebres", valor: 1 }))).toBe("1 día sin stock evitados en los últimos 3 meses");
  });

  it("en el tablero sin caché ofrece calcular, con lo que la persona va a ver; con caché muestra la tarjeta", () => {
    const sin = renderToStaticMarkup(<SeccionAhorro r={{ ok: true, estado: 200, datos: { ...SIN_DATOS, disponible: false, partes: [] }, cabeceras: new Headers() }} calcular={false} />);
    expect(sin).toContain(BOTON_CALCULAR);
    expect(sin).toContain('href="/inicio?ahorro=calcular#t-ahorro"');
    expect(sin).toContain("cuántos días sin stock y cuánta plata parada");
    const con = renderToStaticMarkup(<SeccionAhorro r={{ ok: true, estado: 200, datos: CON_DATOS, cabeceras: new Headers() }} calcular={false} />);
    expect(con).not.toContain(BOTON_CALCULAR);
    expect(partes(con)[0]?.numero).toBe("28 días");
  });

  it("un error solo se muestra si la persona pidió calcular", () => {
    const r = { ok: false as const, estado: 500, error: { codigo: "INTERNO", mensaje: "No pude calcular." }, cabeceras: new Headers() };
    expect(renderToStaticMarkup(<SeccionAhorro r={r} calcular={false} />)).toBe("");
    expect(renderToStaticMarkup(<SeccionAhorro r={r} calcular />)).toContain("No pude calcular.");
  });
});
