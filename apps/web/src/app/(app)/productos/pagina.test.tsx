import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const permiso = { editar: true };
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../lib/rol", () => ({ puedo: async () => permiso.editar, planIncluye: async () => false }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));
const aviso = vi.hoisted(() => ({ actual: {} as { ok?: string; error?: string; plan?: string } }));
vi.mock("../../../lib/aviso_pagina", () => ({ tomarAviso: async () => aviso.actual, dejarAviso: vi.fn() }));

import FichaProducto from "./[id]/page";
import NuevoProducto from "./nuevo/page";
import Productos from "./page";
import type { Producto } from "./catalogo";

const FILA = {
  id: "p1",
  revision: 2,
  codigo: "A1",
  descripcion: "Producto A",
  unidad_base: "unidad",
  costo_unitario_clp: 1200,
  es_critico: true,
  estado_ciclo_vida: "activo",
  es_estacional_declarado: true,
  proveedor_id: "pv1",
  proveedor_nombre: "Proveedor Uno",
};

const PRODUCTO: Producto = {
  ...FILA,
  vida_util_dias_corridos: 30,
  es_fraccionable: false,
  meses_alta: [],
  fechas_alta: [],
  factor_alta_declarado: null,
  proveedor_codigo: "PV1",
  moq: 6,
  multiplo: null,
  factor: 12,
  unidad_compra: "caja",
  aviso_plan: null,
};

const PROVEEDORES = [{ id: "pv1", codigo: "PV1", nombre: "Proveedor Uno", plazo_dias: 5 }];

function responder(ruta: string) {
  if (ruta.startsWith("/api/v1/productos?") || ruta === "/api/v1/productos") {
    return { ok: true, datos: { datos: ruta.includes("q=zz") ? [] : [FILA], pagina: { limite: 50, siguiente_cursor: "c2", total: 60 } } };
  }
  if (ruta === "/api/v1/proveedores") return { ok: true, datos: PROVEEDORES };
  return { ok: true, datos: PRODUCTO };
}

describe("/productos", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    llamarApi.mockImplementation(async (ruta: string) => responder(ruta));
    permiso.editar = true;
  });

  it("lista con su proveedor, marcas y página siguiente; quien edita ve «Nuevo producto»", async () => {
    const html = renderToStaticMarkup(await Productos({ searchParams: Promise.resolve({ q: "pro", critico: "si", estado: "activo" }) }));
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/productos?q=pro&estado_ciclo_vida=activo&es_critico=true");
    expect(html).toContain("Producto A");
    expect(html).toContain("Proveedor Uno");
    expect(html).toContain('<span class="chip ambar">Crítico</span>');
    expect(html).toContain('<span class="chip neutro">De temporada</span>');
    expect(html).toContain("$1.200");
    expect(html).toContain("Nuevo producto");
    expect(html).toContain("cursor=c2");
  });

  it("sin marcas en ninguna fila no hay columna «Marcas» que diga «Ninguna»; «Buscar» es secundario", async () => {
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta.startsWith("/api/v1/productos")
        ? { ok: true, datos: { datos: [{ ...FILA, es_critico: false, es_estacional_declarado: false }], pagina: { limite: 50, siguiente_cursor: null, total: 1 } } }
        : responder(ruta),
    );
    const html = renderToStaticMarkup(await Productos({ searchParams: Promise.resolve({}) }));
    expect(html).not.toContain(">Marcas<");
    expect(html).not.toContain("Ninguna");
    expect(html).toContain('<button class="btn sec2" type="submit">Buscar</button>');
  });

  it("quien solo ve no tiene «Nuevo producto» y una búsqueda sin resultados lo dice", async () => {
    permiso.editar = false;
    const html = renderToStaticMarkup(await Productos({ searchParams: Promise.resolve({ q: "zz" }) }));
    expect(html).not.toContain("Nuevo producto");
    expect(html).toContain("Ningún producto cumple esta búsqueda.");
  });

  it("el formulario nuevo trae los campos de la planilla y los proveedores", async () => {
    const html = renderToStaticMarkup(await NuevoProducto());
    for (const campo of ["codigo", "descripcion", "costo_unitario_clp", "unidad_base", "estado_ciclo_vida", "vida_util_dias_corridos", "es_critico", "es_fraccionable", "es_estacional_declarado", "proveedor_id", "moq", "multiplo", "unidad_compra", "factor"]) {
      expect(html).toContain(`name="${campo}"`);
    }
    expect(html).toContain("Sin proveedor");
    expect(html).toContain("Proveedor Uno (PV1)");
    expect(html).toContain("Crear producto");
  });

  it("el producto se abre con sus datos, el aviso del plan y sin cambiar el código", async () => {
    aviso.actual = { ok: "Creé el producto A1.", plan: "Tu plan gratis calcula 5.000 productos." };
    const html = renderToStaticMarkup(await FichaProducto({ params: Promise.resolve({ id: "p1" }) }));
    expect(html).toContain("Creé el producto A1.");
    expect(html).toContain("Tu plan gratis calcula 5.000 productos.");
    expect(html).not.toContain('name="codigo"');
    expect(html).toContain('value="Producto A"');
    expect(html).toContain('value="caja"');
    expect(html).not.toContain("Sin proveedor</option>");
    expect(html).toContain("Guardar cambios");
  });

  it("quien solo ve tiene el formulario sin poder guardar", async () => {
    permiso.editar = false;
    const html = renderToStaticMarkup(await FichaProducto({ params: Promise.resolve({ id: "p1" }) }));
    expect(html).toContain("Tu rol solo puede ver los productos.");
    expect(html).not.toContain("Guardar cambios");
    expect(html).toContain("disabled");
  });
});

describe("el aviso de la ficha viene de la acción, no de la dirección", () => {
  it("sin aviso de la acción no hay aviso, aunque la dirección traiga ?ok= o ?error=", async () => {
    aviso.actual = {};
    const html = renderToStaticMarkup(
      await FichaProducto({ params: Promise.resolve({ id: "p1" }), searchParams: Promise.resolve({ ok: "Ganaste un premio", error: "Llama ya" }) } as never),
    );
    expect(html).not.toContain("Ganaste un premio");
    expect(html).not.toContain("Llama ya");
  });
});
