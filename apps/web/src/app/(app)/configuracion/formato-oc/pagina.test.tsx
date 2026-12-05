// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const puedo = vi.fn(async () => true);
const redirect = vi.fn((url: string) => {
  throw new Error(`redirigir:${url}`);
});
vi.mock("../../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../../lib/rol", () => ({ puedo: () => puedo() }));
vi.mock("next/navigation", () => ({ redirect: (url: string) => redirect(url) }));

import { type Formato, formatoDelFormulario } from "./formato";
import FormatoOrdenes from "./page";

const CLAVES = [
  "numero_oc", "fecha_oc", "sucursal_codigo", "sucursal_nombre", "proveedor_rut", "proveedor_codigo", "proveedor_nombre", "producto_codigo",
  "codigo_proveedor", "descripcion", "unidad", "cantidad", "precio_unitario_neto", "total_neto", "fecha_esperada", "observacion", "aviso",
] as const;
const CHILE: Formato = {
  plantilla: "chile",
  columnas: CLAVES.map((clave) => ({ clave, nombre: clave === "numero_oc" ? "N° OC" : clave === "cantidad" ? "Cantidad" : `Col ${clave}` })),
  separador: ";",
  formato_fecha: "dd-mm-aaaa",
  separador_decimal: ",",
  encabezado: true,
};
const GENERICA: Formato = { ...CHILE, plantilla: "generica", columnas: CLAVES.map((clave) => ({ clave, nombre: clave })), separador: ",", formato_fecha: "aaaa-mm-dd", separador_decimal: "." };

async function dibujar(datos: Record<string, unknown> = {}) {
  llamarApi.mockImplementation(async () => ({
    ok: true,
    datos: { formato: CHILE, es_por_defecto: true, plantillas: { chile: CHILE, generica: GENERICA }, revision: 4, ...datos },
  }));
  const html = renderToStaticMarkup(await FormatoOrdenes({ searchParams: Promise.resolve({}) }));
  return new DOMParser().parseFromString(html, "text/html");
}

describe("/configuracion/formato-oc", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    puedo.mockImplementation(async () => true);
  });

  it("el Administrador ve la plantilla, las 17 columnas, separadores, fechas, decimales y encabezado", async () => {
    const doc = await dibujar();
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/empresa/formato-oc");
    expect(doc.querySelector("h1")?.textContent).toBe("Formato de órdenes para tu sistema");
    expect([...doc.querySelectorAll("#plantilla option")].map((o) => o.textContent)).toEqual(["Chile (recomendada)", "Genérica"]);
    expect(doc.querySelectorAll('input[name="orden"]')).toHaveLength(17);
    expect(doc.querySelectorAll('input[name="incluir"]')).toHaveLength(14); // las 3 obligatorias siempre van
    expect([...doc.querySelectorAll("th")].map((t) => t.textContent)).toEqual(["Incluir", "Nombre en el archivo", "Orden"]);
    expect(doc.querySelector<HTMLInputElement>("#nombre-numero_oc")?.getAttribute("value")).toBe("N° OC");
    expect([...doc.querySelectorAll("#separador option")].map((o) => o.textContent)).toEqual(["Punto y coma (;)", "Coma (,)"]);
    expect([...doc.querySelectorAll("#formato_fecha option")].map((o) => o.textContent)).toEqual(["dd-mm-aaaa", "aaaa-mm-dd"]);
    expect([...doc.querySelectorAll("#separador_decimal option")].map((o) => o.textContent)).toEqual(["Coma (1,5)", "Punto (1.5)"]);
    expect(doc.body.textContent).toContain("Incluir fila de encabezado");
    expect(doc.querySelector('button[value="numero_oc:arriba"]')?.hasAttribute("disabled")).toBe(true);
    expect(doc.querySelector('button[value="aviso:abajo"]')?.hasAttribute("disabled")).toBe(true);
    expect(doc.body.textContent).not.toContain("Volver a la plantilla de Chile");
  });

  it("con un formato propio, las columnas que no salen quedan al final sin marcar y se ofrece volver a Chile", async () => {
    const propio: Formato = { ...CHILE, columnas: [CHILE.columnas[11], CHILE.columnas[7], CHILE.columnas[0]] };
    const doc = await dibujar({ formato: propio, es_por_defecto: false });
    const orden = [...doc.querySelectorAll<HTMLInputElement>('input[name="orden"]')].map((i) => i.getAttribute("value"));
    expect(orden.slice(0, 3)).toEqual(["cantidad", "producto_codigo", "numero_oc"]);
    expect(doc.querySelector("#incluir-fecha_oc")?.hasAttribute("checked")).toBe(false);
    expect(doc.body.textContent).toContain("Volver a la plantilla de Chile");
  });

  it("sin permiso no muestra el formulario ni llama a la API", async () => {
    puedo.mockImplementation(async () => false);
    const html = renderToStaticMarkup(await FormatoOrdenes({ searchParams: Promise.resolve({}) }));
    expect(html).toContain("Solo un Administrador puede cambiar el formato de las órdenes.");
    expect(html).not.toContain("<form");
    expect(llamarApi).not.toHaveBeenCalled();
  });
});

describe("lo que guarda el formulario", () => {
  function datos(campos: [string, string][]) {
    const f = new FormData();
    for (const [k, v] of campos) f.append(k, v);
    return f;
  }
  const base: [string, string][] = [
    ["plantilla", "chile"],
    ["orden", "numero_oc"], ["orden", "fecha_oc"], ["orden", "producto_codigo"], ["orden", "cantidad"],
    ["incluir", "fecha_oc"],
    ["nombre_numero_oc", " OC "], ["nombre_fecha_oc", "Fecha"], ["nombre_producto_codigo", "SKU"], ["nombre_cantidad", ""],
    ["separador", ","], ["formato_fecha", "aaaa-mm-dd"], ["separador_decimal", "."], ["encabezado", "si"],
  ];

  it("arma columnas incluidas en su orden, con nombres limpios y las obligatorias aunque no vengan marcadas", () => {
    const f = formatoDelFormulario(datos(base), CHILE, { chile: CHILE, generica: GENERICA });
    expect(f.columnas).toEqual([
      { clave: "numero_oc", nombre: "OC" },
      { clave: "fecha_oc", nombre: "Fecha" },
      { clave: "producto_codigo", nombre: "SKU" },
      { clave: "cantidad", nombre: "cantidad" },
    ]);
    expect([f.separador, f.formato_fecha, f.separador_decimal, f.encabezado]).toEqual([",", "aaaa-mm-dd", ".", true]);
  });

  it("«Subir» mueve la columna un lugar antes de guardar y sin encabezado marcado no va encabezado", () => {
    const f = formatoDelFormulario(
      datos([...base.filter(([k]) => k !== "encabezado"), ["mover", "producto_codigo:arriba"]]),
      CHILE,
      { chile: CHILE, generica: GENERICA },
    );
    expect(f.columnas.map((c) => c.clave)).toEqual(["numero_oc", "producto_codigo", "fecha_oc", "cantidad"]);
    expect(f.encabezado).toBe(false);
  });

  it("cambiar de plantilla parte de cero con esa plantilla", () => {
    const f = formatoDelFormulario(datos([...base.slice(1), ["plantilla", "generica"]]), CHILE, { chile: CHILE, generica: GENERICA });
    expect(f).toEqual(GENERICA);
  });
});

describe("guardar", () => {
  it("un 412 dice que otra persona cambió el formato", async () => {
    llamarApi.mockReset();
    llamarApi.mockImplementation(async () => ({ ok: false, estado: 412, error: { codigo: "REVISION_DESACTUALIZADA", mensaje: "x" } }));
    const { enviarFormato } = await import("./acciones");
    await expect(enviarFormato(4, null, "ok")).rejects.toThrow(
      `redirigir:/configuracion/formato-oc?error=${encodeURIComponent("Otra persona cambió este formato recién. Revisa y vuelve a guardar.")}`,
    );
    llamarApi.mockImplementation(async () => ({ ok: true, estado: 200, datos: {} }));
    await expect(enviarFormato(4, null, "Formato guardado. Se usará en todas las descargas.")).rejects.toThrow(
      `redirigir:/configuracion/formato-oc?ok=${encodeURIComponent("Formato guardado. Se usará en todas las descargas.")}`,
    );
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/empresa/formato-oc", { metodo: "PUT", cuerpo: { formato: null }, revision: 4 });
  });
});
