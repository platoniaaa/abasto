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

import { type Formato, formatoDelFormulario, nombreRepetido, vistaPrevia } from "./formato";
import FormatoOrdenes from "./page";

const CLAVES = [
  "numero_oc", "fecha_oc", "sucursal_codigo", "sucursal_nombre", "proveedor_rut", "proveedor_codigo", "proveedor_nombre", "producto_codigo",
  "codigo_proveedor", "descripcion", "unidad", "cantidad", "precio_unitario_neto", "total_neto", "fecha_esperada", "tipo_linea", "observacion", "aviso",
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

async function dibujar(datos: Record<string, unknown> = {}, parametros: Record<string, string> = {}) {
  llamarApi.mockImplementation(async () => ({
    ok: true,
    datos: { formato: CHILE, es_por_defecto: true, plantillas: { chile: CHILE, generica: GENERICA }, revision: 4, ...datos },
  }));
  const html = renderToStaticMarkup(await FormatoOrdenes({ searchParams: Promise.resolve(parametros) }));
  return new DOMParser().parseFromString(html, "text/html");
}

describe("/configuracion/formato-oc", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    puedo.mockImplementation(async () => true);
  });

  it("el Administrador ve la plantilla, las 18 columnas, separadores, fechas, decimales y encabezado", async () => {
    const doc = await dibujar();
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/empresa/formato-oc");
    expect(doc.querySelector("h1")?.textContent).toBe("Formato de órdenes para tu sistema");
    expect([...doc.querySelectorAll("#plantilla option")].map((o) => o.textContent)).toEqual(["Chile (recomendada)", "Genérica"]);
    expect(doc.querySelectorAll('input[name="orden"]')).toHaveLength(18);
    expect(doc.querySelectorAll('input[name="incluir"]')).toHaveLength(13); // las 4 obligatorias (con Aviso) siempre van
    expect(doc.querySelector("#incluir-aviso")).toBeNull();
    expect([...doc.querySelectorAll("th")].map((t) => t.textContent)).toEqual(["Incluir", "Nombre en el archivo", "Qué dato lleva", "Orden"]);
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
    // Las que no salen no se ordenan, y la última que sale no baja hacia ellas.
    expect(doc.querySelector('button[value="fecha_oc:arriba"]')?.hasAttribute("disabled")).toBe(true);
    expect(doc.querySelector('button[value="fecha_oc:abajo"]')?.hasAttribute("disabled")).toBe(true);
    expect(doc.querySelector('button[value="numero_oc:abajo"]')?.hasAttribute("disabled")).toBe(true);
    expect(doc.querySelector('button[value="producto_codigo:abajo"]')?.hasAttribute("disabled")).toBe(false);
  });

  it("muestra qué dato lleva cada columna aunque se haya renombrado, y una vista previa con el formato guardado", async () => {
    const propio: Formato = {
      ...CHILE,
      columnas: [
        { clave: "numero_oc", nombre: "OC" },
        { clave: "producto_codigo", nombre: "SKU" },
        { clave: "codigo_proveedor", nombre: "SKU prov" },
        { clave: "cantidad", nombre: "Cant" },
        { clave: "fecha_oc", nombre: "Fecha" },
        { clave: "aviso", nombre: "Aviso" },
      ],
    };
    const doc = await dibujar({ formato: propio, es_por_defecto: false });
    const fila = (clave: string) => doc.querySelector(`#nombre-${clave}`)?.closest("tr")?.textContent ?? "";
    expect(fila("producto_codigo")).toContain("Tu código del producto");
    expect(fila("codigo_proveedor")).toContain("Código del producto en el catálogo del proveedor");
    expect(doc.querySelector(".vista-previa")?.textContent).toBe("OC;SKU;SKU prov;Cant;Fecha;Aviso\n1024;000123;FE-9;12,5;05-12-2026;");
  });

  it("un aviso sin cambios llega como código conocido; un texto inventado en la dirección no se muestra", async () => {
    const doc = await dibujar({}, { info: "sin_mover" });
    expect(doc.querySelector(".aviso.info")?.textContent).toContain("No se guardó nada: esa columna no sale en el archivo.");
    const otro = await dibujar({}, { info: "Llama al 600 para recuperar tu cuenta" });
    expect(otro.querySelector(".aviso.info")).toBeNull();
    expect(otro.body.textContent).not.toContain("Llama al 600");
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

  it("mover hacia una columna que no sale no cambia nada", () => {
    const f = formatoDelFormulario(datos([...base, ["mover", "cantidad:abajo"]]), CHILE, { chile: CHILE, generica: GENERICA });
    expect(f.columnas.map((c) => c.clave)).toEqual(["numero_oc", "fecha_oc", "producto_codigo", "cantidad"]);
    const conOculta = datos([...base, ["orden", "unidad"], ["orden", "aviso"], ["mover", "aviso:arriba"]]);
    expect(formatoDelFormulario(conOculta, CHILE, { chile: CHILE, generica: GENERICA }).columnas.map((c) => c.clave)).toEqual([
      "numero_oc", "fecha_oc", "producto_codigo", "cantidad", "aviso",
    ]);
  });

  it("la vista previa usa el separador, la fecha y los decimales elegidos", () => {
    const cols: Formato["columnas"] = [{ clave: "cantidad", nombre: "Cantidad, total" }, { clave: "fecha_esperada", nombre: "Llega" }];
    expect(vistaPrevia({ ...GENERICA, columnas: cols })).toEqual(['"Cantidad, total",Llega', "12.5,2026-12-10"]);
    expect(vistaPrevia({ ...CHILE, columnas: cols, encabezado: false })).toEqual(["12,5;10-12-2026"]);
  });

  it("cambiar de plantilla parte de cero con esa plantilla", () => {
    const f = formatoDelFormulario(datos([...base.slice(1), ["plantilla", "generica"]]), CHILE, { chile: CHILE, generica: GENERICA });
    expect(f).toEqual(GENERICA);
  });
});

describe("nombres repetidos", () => {
  it("dos columnas con el mismo nombre (sin importar mayúsculas ni espacios) se detectan", () => {
    const cols = (nombres: string[]): Formato => ({ ...CHILE, columnas: nombres.map((nombre, i) => ({ clave: CLAVES[i], nombre })) });
    expect(nombreRepetido(cols(["OC", "Código", " código "]))).toBe(" código ");
    expect(nombreRepetido(cols(["OC", "Código", "Código prov"]))).toBeNull();
  });
});

describe("guardarDelFormulario", () => {
  const propio: Formato = { ...CHILE, columnas: [CHILE.columnas[0], CHILE.columnas[7], CHILE.columnas[11], CHILE.columnas[16]] };
  const plantillas = { chile: CHILE, generica: GENERICA };
  function formulario(extra: [string, string][] = [], nombres: Record<string, string> = {}) {
    const f = new FormData();
    f.append("plantilla", "chile");
    // Como la pantalla: primero las que salen, en su orden; después las demás.
    const salen = propio.columnas.map((c) => c.clave);
    for (const clave of [...salen, ...CLAVES.filter((c) => !salen.includes(c))]) f.append("orden", clave);
    for (const c of propio.columnas) f.append(`nombre_${c.clave}`, nombres[c.clave] ?? c.nombre);
    f.append("separador", ";");
    f.append("formato_fecha", "dd-mm-aaaa");
    f.append("separador_decimal", ",");
    f.append("encabezado", "si");
    for (const [k, v] of extra) f.append(k, v);
    return f;
  }
  beforeEach(() => {
    llamarApi.mockReset();
    llamarApi.mockImplementation(async () => ({ ok: true, estado: 200, datos: {} }));
  });

  it("con dos columnas del mismo nombre no llama a la API y dice cuál se repite", async () => {
    const { guardarDelFormulario, textoRepetido } = await import("./acciones");
    await expect(guardarDelFormulario(4, propio, plantillas, formulario([], { cantidad: "Col producto_codigo" }))).rejects.toThrow(
      `redirigir:/configuracion/formato-oc?error=${encodeURIComponent(textoRepetido("Col producto_codigo"))}`,
    );
    expect(llamarApi).not.toHaveBeenCalled();
  });

  it("«Subir» en una columna que no sale no guarda ni dice «Formato guardado»", async () => {
    const { guardarDelFormulario } = await import("./acciones");
    await expect(guardarDelFormulario(4, propio, plantillas, formulario([["mover", "unidad:arriba"]]))).rejects.toThrow(
      "redirigir:/configuracion/formato-oc?info=sin_mover",
    );
    expect(llamarApi).not.toHaveBeenCalled();
  });

  it("si además cambió otra cosa, guarda y dice que la columna no se movió", async () => {
    const { TEXTO_GUARDADO_SIN_MOVER, guardarDelFormulario } = await import("./acciones");
    await expect(
      guardarDelFormulario(4, propio, plantillas, formulario([["mover", "unidad:arriba"], ["incluir", "descripcion"]])),
    ).rejects.toThrow(`redirigir:/configuracion/formato-oc?ok=${encodeURIComponent(TEXTO_GUARDADO_SIN_MOVER)}`);
    expect(llamarApi).toHaveBeenCalledTimes(1);
  });

  it("«Bajar» en una columna que sale la mueve y dice «Formato guardado»", async () => {
    const { TEXTO_GUARDADO, guardarDelFormulario } = await import("./acciones");
    await expect(guardarDelFormulario(4, propio, plantillas, formulario([["mover", "numero_oc:abajo"]]))).rejects.toThrow(
      `redirigir:/configuracion/formato-oc?ok=${encodeURIComponent(TEXTO_GUARDADO)}`,
    );
    const cuerpo = llamarApi.mock.calls[0][1].cuerpo as { formato: Formato };
    expect(cuerpo.formato.columnas.map((c) => c.clave)).toEqual(["producto_codigo", "numero_oc", "cantidad", "aviso"]);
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
