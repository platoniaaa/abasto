// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "../../../../api/esquema";

const llamarApi = vi.fn();
vi.mock("../../../../lib/api", () => ({
  llamarApi: (ruta: string) => llamarApi(ruta),
}));
vi.mock("../../../../lib/rol", () => ({
  rolActual: async () => "administrador",
  puedo: async () => true,
}));
vi.mock("../../../../componentes/app/PieHistorial", () => ({
  PieHistorial: () => <p data-pie="historial">pie del plan</p>,
}));

import Detalle from "./page";

type Salida = components["schemas"]["VentaProductoSalida"];
type Fila = components["schemas"]["FilaVentaProducto"];

const S1 = "11111111-1111-4111-8111-111111111111";
const S2 = "22222222-2222-4222-8222-222222222222";
const P1 = "33333333-3333-4333-8333-333333333333";

const fila = (cambios: Partial<Fila> = {}): Fila => ({
  granularidad: "dia",
  fecha: "2026-09-03",
  sucursal_id: S1,
  sucursal: "Centro",
  sucursal_inactiva: false,
  netas: 5,
  devoluciones: 0,
  cargado_en: "2026-09-04T15:00:00Z",
  ...cambios,
});

function salida(cambios: Partial<Salida> = {}): Salida {
  return {
    producto_id: P1,
    codigo: "00123",
    descripcion: "Perno sintético",
    unidad: "metro",
    eliminado: false,
    filas: [fila()],
    netas: 5,
    devoluciones: 0,
    devoluciones_solo_diarias: false,
    huecos: [],
    historial: { desde: null, recortado: false, texto: null },
    periodo_desde: "2026-09-01",
    periodo_hasta: "2026-11-30",
    datos_hasta: "2026-11-25",
    frescura: {
      calculada_en: "2026-11-26T12:00:00Z",
      sucursales: [
        {
          sucursal_id: S1,
          sucursal: "Centro",
          stock_fecha: null,
          stock_atraso_habiles: null,
          stock_estado: "sin_datos",
          ventas_hasta: "2026-11-25",
          ventas_atraso_habiles: 0,
          ventas_estado: "al_dia",
          stock_en_fecha: 0,
          stock_con_foto: 0,
          ventas_ultimo_dia_parcial: false,
        },
      ],
      sincronizaciones: [],
      avisos: [
        {
          codigo: "sin_stock",
          sucursal_id: S1,
          texto: "Todavía no hay stock cargado de Centro.",
        },
      ],
    },
    ...cambios,
  };
}

const responder = (datos: Salida) =>
  llamarApi.mockImplementation(async () => ({ ok: true, datos }));

async function pagina(
  consulta: Record<string, string | string[]> = { producto_id: P1 },
): Promise<Document> {
  const html = renderToStaticMarkup(
    await Detalle({ searchParams: Promise.resolve(consulta) }),
  );
  return new DOMParser().parseFromString(html, "text/html");
}

const texto = (d: Document) => d.body.textContent ?? "";
const enlace = (d: Document, nombre: string) =>
  Array.from(d.querySelectorAll("a")).find((a) => a.textContent === nombre);
const tabla = (d: Document, titulo: string) =>
  d.querySelector(`.tabla-cont[aria-label="${titulo}"]`);
const encabezados = (d: Document, titulo: string) =>
  Array.from(tabla(d, titulo)?.querySelectorAll("thead th") ?? []).map(
    (c) => c.textContent,
  );
const filas = (d: Document, titulo: string) =>
  Array.from(tabla(d, titulo)?.querySelectorAll("tbody tr") ?? []).map((tr) =>
    Array.from(tr.children).map((c) => c.textContent),
  );

describe("/ventas/producto", () => {
  beforeEach(() => llamarApi.mockReset());

  it("pide el mismo período y sucursales, y volver conserva todos los filtros", async () => {
    responder(salida());
    const d = await pagina({
      producto_id: P1,
      mes_desde: "2026-09",
      mes_hasta: "2026-11",
      sucursal_id: `${S1},${S2}`,
      q: "perno",
      orden: "codigo",
      otro: "x",
    });
    expect(llamarApi.mock.calls.map((c) => c[0])).toEqual([
      `/api/v1/ventas/producto?producto_id=${P1}&mes_desde=2026-09&mes_hasta=2026-11&sucursal_id=${S1}%2C${S2}`,
    ]);
    expect(enlace(d, "Ventas")?.getAttribute("href")).toBe(
      `/ventas?mes_desde=2026-09&mes_hasta=2026-11&sucursal_id=${S1}%2C${S2}&q=perno&orden=codigo`,
    );
  });

  it("muestra el producto, la fecha de las ventas y solo los avisos de ventas", async () => {
    responder(salida({ eliminado: true }));
    const d = await pagina();
    expect(d.querySelector("h1")?.textContent).toBe("Perno sintético");
    expect(texto(d)).toContain("00123");
    expect(texto(d)).toContain("Producto eliminado");
    expect(texto(d)).toContain("Centro: ventas cargadas hasta el 25-11-2026.");
    expect(texto(d)).not.toContain("Todavía no hay stock cargado");
    expect(texto(d)).toContain(
      "Solo aparecen los días con ventas de este producto.",
    );
    responder(salida({ descripcion: null }));
    expect((await pagina()).querySelector("h1")?.textContent).toBe(
      "Sin descripción",
    );
  });

  it("día y mes separados, devoluciones, día de carga en Santiago y sucursal inactiva", async () => {
    responder(
      salida({
        filas: [
          fila({
            granularidad: "mes",
            fecha: "2026-09-01",
            netas: 100,
            devoluciones: null,
            cargado_en: "2026-10-02T02:00:00Z",
          }),
          fila({
            netas: 12.341,
            devoluciones: -2,
            sucursal: "Vieja",
            sucursal_inactiva: true,
          }),
        ],
      }),
    );
    const d = await pagina();
    expect(encabezados(d, "Ventas del producto")).toEqual([
      "Fecha o mes",
      "Sucursal",
      "Unidades netas",
      "Devoluciones",
      "Cargado el",
    ]);
    expect(filas(d, "Ventas del producto")).toEqual([
      [
        "septiembre 2026 · informado por mes",
        "Centro",
        "100",
        "—",
        "01-10-2026",
      ],
      ["03-09-2026", "ViejaSucursal inactiva", "12,341", "-2", "04-09-2026"],
    ]);
    expect(texto(d)).toContain(
      "Hay ventas informadas por mes: se muestran solo como total del mes.",
    );
    expect(
      d
        .querySelector('ul.tarjetas-movil[aria-label="Ventas del producto"]')
        ?.querySelectorAll(":scope > li"),
    ).toHaveLength(2);
  });

  it("el total es el de la API, con su unidad y el rótulo de solo diarias; la web no suma", async () => {
    responder(
      salida({
        netas: 112.3419,
        devoluciones: -2,
        devoluciones_solo_diarias: true,
      }),
    );
    const d = await pagina();
    expect(filas(d, "Totales por unidad")).toEqual([
      ["metro", "112,3419", "-2solo ventas diarias"],
    ]);
  });

  it("avisa el mes en curso con la fecha de la API, y no si el período ya terminó", async () => {
    const aviso =
      "Noviembre 2026 está en curso: ventas hasta el 25-11-2026. No lo compares con un mes completo.";
    responder(salida());
    expect(texto(await pagina())).toContain(aviso);
    responder(
      salida({ periodo_desde: "2026-08-01", periodo_hasta: "2026-10-31" }),
    );
    expect(texto(await pagina())).not.toContain("en curso");
    responder(salida({ datos_hasta: null }));
    expect(texto(await pagina())).not.toContain("en curso");
  });

  it("huecos, historial de Gratis y pie del plan", async () => {
    const recorte =
      "Totales desde el 01-09-2026. Tu plan muestra los últimos 3 meses.";
    responder(
      salida({
        huecos: [
          {
            sucursal_id: S1,
            sucursal: "Centro",
            dias: 1,
            fechas: ["2026-09-04"],
            mas: 0,
          },
        ],
        historial: { desde: "2026-09-01", recortado: true, texto: recorte },
      }),
    );
    const d = await pagina();
    expect(texto(d)).toContain(
      "Centro: 1 días hábiles sin ninguna venta cargada (04-09-2026). Puede que no se haya vendido o que falte subirlos.",
    );
    expect(texto(d)).toContain(recorte);
    expect(d.querySelector("[data-pie]")).not.toBeNull();
  });

  it("sin ventas en el período lo dice, sin tablas ni totales", async () => {
    responder(salida({ filas: [], netas: 0, devoluciones: null }));
    const d = await pagina();
    expect(texto(d)).toContain(
      "Este producto no tiene ventas cargadas en el período.",
    );
    expect(d.querySelector("table")).toBeNull();
    expect(texto(d)).not.toContain("Solo aparecen los días");
  });

  it("con todo el período fuera del plan dice eso y no que el producto no tiene ventas", async () => {
    const fuera =
      "Ese período está fuera de los 3 meses que muestra tu plan. Tus datos siguen guardados.";
    responder(
      salida({
        filas: [],
        netas: 0,
        devoluciones: null,
        historial: { desde: "2026-09-01", recortado: true, texto: fuera },
      }),
    );
    // La API no dice «fuera» aparte: se reconoce porque el período pedido termina antes de lo visible.
    const d = await pagina({
      producto_id: P1,
      mes_desde: "2026-01",
      mes_hasta: "2026-03",
    });
    expect(texto(d)).toContain(fuera);
    expect(texto(d)).not.toContain("Este producto no tiene ventas");
    expect(d.querySelector("table")).toBeNull();
  });

  it("si falla hay una alerta, se puede volver y no hay tabla", async () => {
    llamarApi.mockResolvedValue({
      ok: false,
      estado: 404,
      error: {
        codigo: "NO_ENCONTRADO",
        mensaje: "No encontramos ese producto.",
      },
    });
    const d = await pagina({ producto_id: P1, q: "perno" });
    expect(d.querySelector('[role="alert"]')?.textContent).toContain(
      "No pudimos traer los datos. Vuelve a intentarlo.",
    );
    expect(d.querySelector("table")).toBeNull();
    expect(enlace(d, "Ventas")?.getAttribute("href")).toBe("/ventas?q=perno");
  });

  it("es solo de lectura", async () => {
    responder(salida());
    const d = await pagina();
    expect(d.querySelectorAll("button, form, [style]")).toHaveLength(0);
  });
});
