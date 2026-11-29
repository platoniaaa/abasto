import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../lib/rol", () => ({ puedo: async () => true }));

import type { Ahorro } from "../abastin/Ahorro";
import PruebaConElPasado, { type Simulacion, avisoComparables, fecha } from "./page";

const NOTA =
  "Es una simulación con tus ventas reales. Los días que no tuviste stock estimo lo que habrías vendido, salvo que hayas estado sin stock casi todo el tiempo: ahí cuento solo lo que vendiste, y eso me favorece. No sabe de ofertas ni de problemas del proveedor, así que tómala como referencia.";
const BASE: Simulacion = {
  titulo: "Si hubieras seguido a Abasto los últimos 3 meses",
  meses: 3,
  desde: "2026-07-30",
  hasta: "2026-10-30",
  suficiente: true,
  texto_insuficiente: null,
  dias_quiebre_real: 42,
  dias_quiebre_abasto: 3,
  inmovilizado_real_clp: 800000,
  inmovilizado_abasto_clp: 950000,
  pedidos_reales: null,
  pedidos_abasto: 12,
  texto_sin_pedidos: "No sé cuántos pedidos hiciste: no los registraste en Abasto.",
  n_evaluables: 2,
  n_total: 3,
  n_comparables_quiebre: 2,
  n_comparables_inmovilizado: 2,
  destacados: [
    {
      producto_id: "p1", sucursal_id: "s1", codigo: "A1", descripcion: "Producto Uno", sucursal: "Casa Matriz",
      dias_quiebre_real: 40, dias_quiebre_abasto: 2, venta_perdida_abasto_unidades: 0, inmovilizado_real_clp: 2250,
      inmovilizado_abasto_clp: 30000, pedidos_abasto: 6, pedidos_reales: null, evaluable: true, motivo_no_evaluable: null,
      texto_no_evaluable: null,
    },
  ],
  no_evaluables: [
    {
      producto_id: "p3", sucursal_id: "s1", codigo: "C1", descripcion: "Producto Tres", sucursal: "Casa Matriz",
      dias_quiebre_real: null, dias_quiebre_abasto: 0, venta_perdida_abasto_unidades: 0, inmovilizado_real_clp: null,
      inmovilizado_abasto_clp: 0, pedidos_abasto: 0, pedidos_reales: null, evaluable: false,
      motivo_no_evaluable: "SIN_FOTO_INICIAL", texto_no_evaluable: "No tengo una foto de stock de hace 3 meses.",
    },
  ],
  nota: NOTA,
};

async function pagina(datos: Partial<Simulacion> | null, error?: string, ahorro?: Ahorro): Promise<string> {
  llamarApi.mockImplementation(async (...a: unknown[]) => {
    const ruta = String(a[0]);
    if (ruta.startsWith("/api/v1/ahorro")) return ahorro ? { ok: true, datos: ahorro } : { ok: false, error: { mensaje: "sin ahorro" } };
    return error ? { ok: false, error: { mensaje: error } } : { ok: true, datos: { ...BASE, ...datos } };
  });
  return renderToStaticMarkup(await PruebaConElPasado());
}

const AHORRO: Ahorro = {
  disponible: true, horas_mes: 6, minutos_por_producto: 2, minutos_por_pedido: 15, quiebres_evitados_dias: 39,
  inmovilizado_liberado_clp: 0, costo_pedidos_ahorro_anual_clp: null, partes_sin_dato: ["costo_pedir"],
  partes: [
    { parte: "quiebres", valor: 39, formula: "", formula_con_numeros: "42 − 3 = 39 días", origen: "", falta: null, texto_falta: null, sin_ganancia: false, texto_sin_ganancia: null, provisional: false },
    { parte: "costo_pedidos", valor: null, formula: "", formula_con_numeros: "", origen: "", falta: "costo_pedir", texto_falta: "Pon el costo de pedir de tus proveedores para ver este ahorro.", sin_ganancia: false, texto_sin_ganancia: null, provisional: false },
  ],
  desde: "2026-07-30", hasta: "2026-10-30", leyenda: "Son estimaciones de Abasto con tus datos. Tú decides qué hacer.", nota: "",
};

describe("/prueba-con-el-pasado", () => {
  beforeEach(() => llamarApi.mockReset());

  it("muestra lo que pasó contra lo que habría pasado con Abasto", async () => {
    const html = await pagina({});
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/simulacion");
    expect(html).toContain("Si hubieras seguido a Abasto los últimos 3 meses");
    expect(html).toContain("Lo que pasó");
    expect(html).toContain("Con Abasto");
    expect(html).toContain("Días sin stock");
    expect(html).toContain("Plata inmovilizada promedio");
    expect(html).toContain("Pedidos");
    expect(html).toContain("42 días");
    expect(html).toContain("$800.000");
    expect(html).toContain("$950.000");
    expect(html).toContain("Mejor con Abasto");
    expect(html).toContain("En esto no habrías ganado"); // si Abasto lo habría hecho peor, se muestra igual
    expect(html).toContain("No sé cuántos pedidos hiciste: no los registraste en Abasto.");
    expect(html).toContain("Del 30-07-2026 al 30-10-2026");
    expect(html).toContain("Producto Uno");
    expect(html).toContain("No tengo una foto de stock de hace 3 meses.");
    expect(html).toContain(NOTA);
    expect(html).toContain("Abasto sugiere, tú decides: nada se pide sin tu aprobación.");
  });

  it("con la simulación en caché muestra lo que habrías ahorrado", async () => {
    const html = await pagina({}, undefined, AHORRO);
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/ahorro?en_cache=true");
    expect(html).toContain("Lo que habrías ahorrado");
    // El número va destacado aparte de su frase: se compara el texto sin etiquetas.
    expect(html.replace(/<[^>]+>/g, "")).toContain("39 días sin stock evitados en los últimos 3 meses");
    expect(html).toContain("Pon el costo de pedir de tus proveedores para ver este ahorro.");
    expect(html).toContain("Son estimaciones de Abasto con tus datos. Tú decides qué hacer.");
    expect(await pagina({})).not.toContain("Lo que habrías ahorrado"); // si el ahorro falla, la página sigue
  });

  it("sin historia suficiente lo dice y no muestra números", async () => {
    const texto = "Todavía no tengo historia suficiente para probar con el pasado: necesito al menos 6 meses de ventas y una foto de stock de hace 3 meses. Súbelos y lo hago.";
    const html = await pagina({ suficiente: false, texto_insuficiente: texto, destacados: [], no_evaluables: [], n_total: 0 });
    expect(html).toContain(texto);
    expect(html).not.toContain("Días sin stock");
    expect(html).not.toContain("$");
  });

  it("avisa cuando no todos los productos tienen con qué comparar, también con cero", async () => {
    const html = await pagina({ n_comparables_quiebre: 0, n_comparables_inmovilizado: 1 });
    expect(html).toContain("No puedo comparar los días sin stock: no tengo fotos de stock suficientes de lo que pasó.");
    expect(html).toContain("Comparo la plata inmovilizada solo de 1 producto: de los demás no tengo fotos de stock suficientes.");
    expect(html).not.toContain("de 0 productos");
    expect(avisoComparables(2, 2, "los días sin stock")).toBeNull();
    expect(avisoComparables(3, 5, "los días sin stock")).toBe("Comparo los días sin stock solo de 3 productos: de los demás no tengo fotos de stock suficientes.");
  });

  it("si la API falla muestra su mensaje", async () => {
    const html = await pagina(null, "Sube la planilla de ventas para probar con el pasado.");
    expect(html).toContain("Sube la planilla de ventas para probar con el pasado.");
  });

  it("fecha dd-mm-aaaa", () => {
    expect(fecha("2026-07-30")).toBe("30-07-2026");
  });
});
