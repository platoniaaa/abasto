import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a) }));

import Indicadores from "./page";

const indicador = (clave: string, estado: "calculado" | "faltan_datos", valor: number | null, grupo: string, extra: object = {}) => ({
  clave,
  titulo: `Título técnico ${clave}`,
  grupo,
  estado,
  valor,
  unidad: "CLP",
  texto: estado === "calculado" ? "Lo que tienes en productos que no se venden hace más de 6 meses." : null,
  motivo: estado === "faltan_datos" ? "Motivo técnico de la API." : null,
  como_se_calcula: "Fórmula.",
  detalle: {},
  ...extra,
});

const TABLERO = {
  datos: { empresa: "E", proveedores: 1, productos: 1, ventas: 1, ventas_hasta: "2026-11-20", stock: 1, stock_fecha: "2026-11-20" },
  corrida: { fecha_corte: "2026-11-28", creado_en: "2026-11-28T10:00:00Z", dias_ventana: 90 },
  semaforo: null,
  indicadores: null,
  indicadores_04: [
    indicador("disponibilidad_ab", "faltan_datos", null, "¿Me falta lo importante?"),
    indicador("venta_perdida", "faltan_datos", null, "¿Me falta lo importante?"),
    indicador("sin_movimiento", "calculado", 0, "¿Tengo plata dormida?"),
  ],
  salud: { color: "rojo", dias_sin_stock: 8, negativos: 0, total: 10, fraccion_negativos: 0 },
  borradores: [],
};

beforeEach(() => {
  llamarApi.mockReset().mockImplementation(async (ruta: string) =>
    ruta.endsWith("/tablero") ? { ok: true, datos: TABLERO } : { ok: false, estado: 404, error: { mensaje: "No." } },
  );
});

it("cada «Faltan datos» trae un botón con el siguiente paso, en palabras del dueño", async () => {
  const html = renderToStaticMarkup(await Indicadores());
  expect(html).toContain("Venta que se te escapó por falta de stock");
  expect(html).toMatch(/href="\/datos"[^>]*>Subir mis precios de venta</);
  expect(html).not.toContain("&quot;Faltan datos&quot;");
  expect(html).toContain("«Faltan datos»");
});

it("esconde la tarjeta A/B mientras el cálculo no exista y no muestra un $0 como cifra", async () => {
  const html = renderToStaticMarkup(await Indicadores());
  expect(html).not.toContain('data-indicador="disponibilidad_ab"');
  expect(html).not.toContain('class="cifra">$0');
  expect(html).toContain("Por ahora, nada:");
});

it("en Salud de tus datos marca la fila que causa el estado y dice cómo seguir", async () => {
  const html = renderToStaticMarkup(await Indicadores());
  expect(html).toContain("Tu stock tiene 8 días: sube el de hoy");
  expect(html).toMatch(/fila-dato fila-dato--causa"><span>Días desde la última carga de stock/);
  expect(html.match(/fila-dato--causa/g)).toHaveLength(1);
});
