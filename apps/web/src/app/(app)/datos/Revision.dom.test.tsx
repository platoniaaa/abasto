// @vitest-environment jsdom
import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type { Analisis, Opciones } from "./carga";
import { Revision } from "./Revision";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
});

afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
});

const ANALISIS: Analisis = {
  tipo: "productos",
  hojas: [{ nombre: "Productos", filas: 12, reconoce: true }],
  hoja: "Productos",
  fila_encabezado: 5,
  columnas: [
    { posicion: 0, encabezado: "Cód. Artículo", campo: null, origen: "ninguno", similitud: null, propuesto: null },
    { posicion: 3, encabezado: "Unidad de venta", campo: null, origen: "similitud", similitud: 0.8, propuesto: "unidad" },
  ],
  campos: [
    { nombre: "codigo_producto", encabezado: "Código producto", obligatorio: true, ayuda: "" },
    { nombre: "unidad", encabezado: "Unidad", obligatorio: false, ayuda: "" },
  ],
  faltantes: ["Código producto"],
  granularidad: null,
  filas_leidas: 0,
  total_errores: 1,
  errores: [{ fila: 5, columna: "", mensaje: "Falta asignar: Código producto." }],
  columnas_ignoradas: [],
  resumen: ["Omitimos 1 fila de totales (fila 12)."],
  duplicados: [{ clave: "ab100", variantes: ["AB-100", "ab100"], filas: [2, 3], propuesto: "AB-100", existente: false }],
  vista_previa: [],
  lista_para_confirmar: false,
  opciones: { mapeo: {}, fusiones: [] },
};

function pintar(opciones: Opciones, alCambiar = vi.fn(), alConfirmar = vi.fn()) {
  act(() =>
    raiz.render(
      <Revision archivo="p.xlsx" analisis={ANALISIS} opciones={opciones} error={null} alCambiar={alCambiar} alRevisar={vi.fn()} alConfirmar={alConfirmar} alDescartar={vi.fn()} />,
    ),
  );
}

test("muestra la propuesta, lo que se limpió y los duplicados sin fusionar; no deja confirmar con faltantes", () => {
  const alCambiar = vi.fn();
  pintar({ mapeo: { "0": null, "3": null }, fusiones: [] }, alCambiar);
  expect(contenedor.textContent).toContain("se parece a Unidad (80%)");
  expect(contenedor.textContent).toContain("Omitimos 1 fila de totales");
  expect(contenedor.textContent).toContain("Falta elegir la columna de: Código producto");
  const confirmar = [...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Confirmar y guardar");
  expect(confirmar?.disabled).toBe(true);
  const casilla = contenedor.querySelector<HTMLInputElement>("#dup-ab100");
  expect(casilla?.checked).toBe(false);
  act(() => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Usar Unidad")?.click());
  expect(alCambiar).toHaveBeenCalledWith({ mapeo: { "0": null, "3": "unidad" }, fusiones: [] });
  act(() => casilla?.click());
  expect(alCambiar).toHaveBeenLastCalledWith({ mapeo: { "0": null, "3": null }, fusiones: [{ variantes: ["AB-100", "ab100"], destino: "AB-100" }] });
});

test.each([
  ["ideal", 25, "Con esta carga tengo 25 meses de ventas. Con eso veo bien la temporada."],
  ["ok", 13, "Con esta carga tengo 13 meses de ventas. Sirve; con 24 meses vería mejor la temporada."],
  ["sin_temporada", 6, "Con esta carga tengo solo 6 meses de ventas. Te sugiero cantidades, pero sin un año completo no veo la temporada. Lo ideal son 12 meses (mejor 24)."],
  ["provisional", 2, "Con esta carga tengo solo 2 meses de ventas. Mis cantidades serán provisionales y chicas, y tendrás que confirmarlas. Súbeme 12 meses (ideal 24)."],
  ["muy_corto", 0, "Tengo menos de un mes de ventas. Así no puedo sugerir cantidades: súbeme al menos 12 meses (ideal 24)."],
] as const)("en ventas avisa los meses que tendré (%s)", (aviso, meses, texto) => {
  const ventas: Analisis = { ...ANALISIS, tipo: "ventas", aviso_meses: aviso, aviso_meses_texto: texto, meses_total: meses, meses_archivo: meses };
  act(() =>
    raiz.render(
      <Revision archivo="v.xlsx" analisis={ventas} opciones={{ mapeo: {}, fusiones: [] }} error={null} alCambiar={vi.fn()} alRevisar={vi.fn()} alConfirmar={vi.fn()} alDescartar={vi.fn()} />,
    ),
  );
  expect(contenedor.querySelector('[aria-label="Meses de ventas"]')?.textContent).toBe(texto);
});

test("en productos no hay aviso de meses", () => {
  pintar({ mapeo: {}, fusiones: [] });
  expect(contenedor.querySelector('[aria-label="Meses de ventas"]')).toBeNull();
});

const SIN_SUCURSAL = "Este archivo no indica sucursal: se guardará en Casa Matriz. Confirma antes de seguir.";
const PERIODO = "Reemplazar todo el período (esas 3 filas se borran)";
const PARES = "Actualizar solo los productos de este archivo (las demás se conservan)";
const PIERDE = "Este archivo reemplaza las ventas de Casa Matriz del 01-09-2026 al 03-09-2026. Hay 3 filas de 1 productos que no vienen en él.";

const FECHA = { posicion: 0, encabezado: "Fecha", campo: "fecha", origen: "plantilla", similitud: null, propuesto: null } as const;
const LISTA: Analisis = { ...ANALISIS, tipo: "ventas", columnas: [FECHA], campos: [], faltantes: [], errores: [], total_errores: 0, duplicados: [], lista_para_confirmar: true };

const CON_PERDIDAS: Analisis = {
  ...LISTA,
  aviso_meses_texto: "Meses sin borrar.",
  reemplazo: {
    sucursales: [{ sucursal_id: "s1", texto: PIERDE }],
    opciones: [
      { valor: "periodo", texto: PERIODO, aviso_meses_texto: "Meses al borrar." },
      { valor: "pares", texto: PARES, aviso_meses_texto: "Meses sin borrar." },
    ],
  },
};

const INICIAL: Opciones = { hoja: "Productos", fila_encabezado: 5, mapeo: { "0": "fecha" }, fusiones: [] };

function Vivo({ analisis, alConfirmar }: { analisis: Analisis; alConfirmar: (o: Opciones) => void }) {
  const [opciones, setOpciones] = useState<Opciones>({ ...INICIAL });
  return <Revision archivo="v.xlsx" analisis={analisis} opciones={opciones} error={null} alCambiar={setOpciones} alRevisar={vi.fn()} alConfirmar={alConfirmar} alDescartar={vi.fn()} />;
}

const boton = () => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Confirmar y guardar") as HTMLButtonElement;
const opcion = (texto: string) => [...contenedor.querySelectorAll("label")].find((l) => l.textContent === texto)?.querySelector("input") as HTMLInputElement;

test.each([
  ["periodo", PERIODO, "Meses al borrar."],
  ["pares", PARES, "Meses sin borrar."],
] as const)("si se perderían ventas no confirma sin elegir (%s)", (modo, texto, meses) => {
  const alConfirmar = vi.fn();
  act(() => raiz.render(<Vivo analisis={CON_PERDIDAS} alConfirmar={alConfirmar} />));
  expect(contenedor.textContent).toContain(PIERDE);
  expect(opcion(PERIODO).checked || opcion(PARES).checked).toBe(false);
  expect(boton().disabled).toBe(true);
  act(() => opcion(texto).click());
  expect(contenedor.querySelector('[aria-label="Meses de ventas"]')?.textContent).toBe(meses);
  expect(boton().disabled).toBe(false);
  act(() => boton().click());
  expect(alConfirmar).toHaveBeenCalledWith({ ...INICIAL, reemplazar: modo });
});

test("sin nada que perder no pregunta", () => {
  act(() => raiz.render(<Vivo analisis={{ ...LISTA, reemplazo: null }} alConfirmar={vi.fn()} />));
  expect(contenedor.querySelector('input[type="radio"]')).toBeNull();
  expect(boton().disabled).toBe(false);
});

test.each(["ventas", "stock"] as const)("un archivo de %s sin sucursal pide confirmarlo", (tipo) => {
  act(() => raiz.render(<Vivo analisis={{ ...LISTA, tipo, aviso_sucursal: SIN_SUCURSAL }} alConfirmar={vi.fn()} />));
  expect(boton().disabled).toBe(true);
  act(() => opcion(SIN_SUCURSAL).click());
  expect(boton().disabled).toBe(false);
});

const PREGUNTA = "¿De qué fecha es este stock?";
const SIN_FECHA: Analisis = { ...LISTA, tipo: "stock", fecha_stock: { pregunta: PREGUNTA, maxima: "2026-11-26" } };
const campoFecha = () => contenedor.querySelector<HTMLInputElement>('input[type="date"]');
const escribirFecha = (valor: string) =>
  act(() => {
    const campo = campoFecha() as HTMLInputElement;
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(campo, valor);
    campo.dispatchEvent(new Event("input", { bubbles: true }));
  });

test("un stock sin fecha la pregunta, sin valor puesto y no futura, y no confirma sin ella", () => {
  const alConfirmar = vi.fn();
  act(() => raiz.render(<Vivo analisis={SIN_FECHA} alConfirmar={alConfirmar} />));
  expect(contenedor.querySelector('label[for="fecha-stock"]')?.textContent).toBe(PREGUNTA);
  expect(campoFecha()?.value).toBe("");
  expect(campoFecha()?.max).toBe("2026-11-26");
  expect(campoFecha()?.required).toBe(true);
  expect(boton().disabled).toBe(true);
  escribirFecha("2026-11-20");
  expect(boton().disabled).toBe(false);
  escribirFecha("");
  expect(boton().disabled).toBe(true);
  escribirFecha("2026-11-20");
  act(() => boton().click());
  expect(alConfirmar).toHaveBeenCalledWith({ ...INICIAL, fecha_stock: "2026-11-20" });
});

test("un stock de hace más de 10 años no se confirma y dice por qué, con el texto de la API", () => {
  const aviso = "La fecha no puede ser anterior al 26-11-2016: son más de 10 años.";
  const analisis: Analisis = { ...SIN_FECHA, fecha_stock: { pregunta: PREGUNTA, minima: "2016-11-26", maxima: "2026-11-26", aviso_minima: aviso } };
  act(() => raiz.render(<Vivo analisis={analisis} alConfirmar={vi.fn()} />));
  expect(campoFecha()?.min).toBe("2016-11-26");
  expect(contenedor.textContent).not.toContain(aviso);
  for (const mala of ["0026-11-20", "2016-11-25"]) {
    escribirFecha(mala);
    expect(boton().disabled).toBe(true);
    expect(contenedor.textContent).toContain(aviso);
  }
  escribirFecha("2016-11-26");
  expect(boton().disabled).toBe(false);
  expect(contenedor.textContent).not.toContain(aviso);
});

test("un stock con fecha en el archivo no pregunta", () => {
  act(() => raiz.render(<Vivo analisis={{ ...LISTA, tipo: "stock", fecha_stock: null }} alConfirmar={vi.fn()} />));
  expect(campoFecha()).toBeNull();
  expect(boton().disabled).toBe(false);
});

// --- Cargas sin trabas (04-12-2026): problemas agrupados, orden de las planillas, ventas sin Cantidad y fecha opcional

test("los problemas se ven agrupados y el orden de las planillas va primero", () => {
  const analisis: Analisis = {
    ...LISTA,
    tipo: "stock",
    lista_para_confirmar: false,
    total_errores: 56312,
    errores: [{ fila: 2, columna: "Código producto", mensaje: "El producto X no existe. Súbelo primero en la planilla de productos." }],
    grupos_errores: [
      { tipo: "producto", columna: "Código producto", titulo: "Productos que no están en Abasto", texto: "28.156 filas con 900 códigos…", cantidad: 28156, distintos: 900, filas: [2, 3] },
      { tipo: "sucursal", columna: "Sucursal", titulo: "Sucursales que no están creadas", texto: "28.156 filas de 2 sucursales…", cantidad: 28156, distintos: 2, filas: [2, 3] },
    ],
    aviso_orden: { titulo: "Primero sube tus productos", texto: "Todavía no tienes productos en Abasto.", pasos: ["Sucursales: …", "Proveedores.", "Productos.", "Ventas.", "Stock."], filas: 28156 },
  };
  act(() => raiz.render(<Vivo analisis={analisis} alConfirmar={vi.fn()} />));
  expect(contenedor.querySelector('[role="alert"]')?.textContent).toContain("Primero sube tus productos");
  expect([...contenedor.querySelectorAll('[aria-label="Orden de las planillas"] li')].map((l) => l.textContent)).toEqual(["Sucursales: …", "Proveedores.", "Productos.", "Ventas.", "Stock."]);
  expect(contenedor.textContent).toContain("56.312 problemas de 2 tipos");
  expect(contenedor.querySelectorAll('[aria-label="Problemas por tipo"] li')).toHaveLength(2);
  expect(contenedor.textContent).not.toContain("Fila 2:");
  expect(boton().disabled).toBe(true);
});

test("las ventas sin Cantidad se omiten si no eliges otra cosa; dejarlas en cero pide revisar de nuevo", () => {
  const alConfirmar = vi.fn();
  act(() => raiz.render(<Vivo analisis={{ ...LISTA, sin_cantidad: { filas: 6051, eleccion: "omitir" } }} alConfirmar={alConfirmar} />));
  expect(contenedor.textContent).toContain("6.051 filas de ventas vienen sin Cantidad");
  expect(opcion("Omitir esas filas (no se guardan)").checked).toBe(true);
  expect(boton().disabled).toBe(false);
  act(() => opcion("Dejarlas en cero").click());
  expect(boton().disabled).toBe(true);
  expect([...contenedor.querySelectorAll("button")].some((b) => b.textContent === "Revisar con estos cambios")).toBe(true);
});

test("revisado con cero, se confirma con cero", () => {
  const alConfirmar = vi.fn();
  function ConCero() {
    const [o, setO] = useState<Opciones>({ ...INICIAL, sin_cantidad: "cero" });
    return <Revision archivo="v.xlsx" analisis={{ ...LISTA, sin_cantidad: { filas: 1, eleccion: "cero" } }} opciones={o} error={null} alCambiar={setO} alRevisar={vi.fn()} alConfirmar={alConfirmar} alDescartar={vi.fn()} />;
  }
  act(() => raiz.render(<ConCero />));
  expect(opcion("Dejarlas en cero").checked).toBe(true);
  act(() => boton().click());
  expect(alConfirmar).toHaveBeenCalledWith({ ...INICIAL, sin_cantidad: "cero" });
});

test("con la fecha del stock opcional se confirma sin elegirla y dice que vale la de hoy", () => {
  const aviso = "El archivo no trae Fecha: si no eliges otra, guardamos el stock con la de hoy, 04-12-2026.";
  const analisis: Analisis = { ...SIN_FECHA, fecha_stock: { pregunta: PREGUNTA, maxima: "2026-12-04", opcional: true, por_omision: "2026-12-04", aviso } };
  const alConfirmar = vi.fn();
  act(() => raiz.render(<Vivo analisis={analisis} alConfirmar={alConfirmar} />));
  expect(campoFecha()?.required).toBe(false);
  expect(contenedor.textContent).toContain(aviso);
  expect(boton().disabled).toBe(false);
  escribirFecha("2026-12-01");
  expect(contenedor.textContent).not.toContain(aviso);
  act(() => boton().click());
  expect(alConfirmar).toHaveBeenCalledWith({ ...INICIAL, fecha_stock: "2026-12-01" });
});

test("las columnas obligatorias llevan * en la ayuda de columnas", () => {
  pintar({ mapeo: {}, fusiones: [] });
  expect(contenedor.textContent).toContain("Las columnas con * son obligatorias.");
  expect([...contenedor.querySelectorAll('[aria-label="Columnas de la planilla"] strong')].map((s) => s.textContent)).toEqual(["Código producto *", "Unidad"]);
});
