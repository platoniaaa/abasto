// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "../../../api/esquema";

const llamarApi = vi.fn();
const sesion = { rol: "administrador" };
vi.mock("../../../lib/api", () => ({
  llamarApi: (ruta: string) => llamarApi(ruta),
}));
vi.mock("../../../lib/rol", async () => {
  const { puede } = await vi.importActual<
    typeof import("../../../lib/permisos")
  >("../../../lib/permisos");
  return {
    rolActual: async () => sesion.rol,
    puedo: async (accion: Parameters<typeof puede>[0]) =>
      puede(accion, sesion.rol),
  };
});
vi.mock("../../../componentes/app/PieHistorial", () => ({
  PieHistorial: () => <p data-pie="historial">pie del plan</p>,
}));

import Cargando from "./loading";
import Compras from "./page";

type Ordenes = components["schemas"]["ComprasSalida"];
type Orden = components["schemas"]["FilaCompra"];
type Lineas = components["schemas"]["ComprasLineasSalida"];
type Linea = components["schemas"]["FilaCompraLinea"];
type Recepciones = components["schemas"]["RecepcionesSalida"];
type Recepcion = components["schemas"]["FilaRecepcion"];

const S1 = "11111111-1111-4111-8111-111111111111";
const S2 = "22222222-2222-4222-8222-222222222222";
const O1 = "33333333-3333-4333-8333-333333333333";
const V1 = "44444444-4444-4444-8444-444444444444";
const V2 = "55555555-5555-4555-8555-555555555555";

const ALCANCE =
  "Aquí ves solo lo que pediste y recibiste en Abasto. Las compras hechas por fuera no aparecen.";
const AYUDA_MONTO =
  "El monto es una estimación sin IVA con los costos que tenía cada orden al armarse, e incluye lo cancelado. No es lo facturado ni lo pagado.";
const AYUDA_CANCELADO =
  "Cancelado incluye saldos que se cerraron solos al recibir al menos el 95 % de la línea.";
const RECORTADO =
  "Incluye las órdenes abiertas y las cerradas desde el 01-09-2026. No es el total de un período.";
const FUERA =
  "Ese período está fuera de los 3 meses que muestra tu plan. Tus datos siguen guardados.";
const SIN_COMPRAS = "Todavía no hay compras enviadas desde Abasto.";
const SIN_FILTRADAS = "Ninguna compra cumple estos filtros.";
const SIN_RECEPCIONES = "Todavía no hay recepciones registradas.";
const SIN_HISTORIAL = { desde: null, recortado: false, texto: null };

const orden = (cambios: Partial<Orden> = {}): Orden => ({
  orden_id: O1,
  numero: 12,
  fecha: "2026-11-04",
  proveedor: "Proveedor Sintético",
  sucursal: "Centro",
  estado: "enviada",
  estado_texto: "Enviada",
  lineas: 3,
  lineas_sin_costo: 0,
  monto_estimado_clp: 1234567,
  es_atrasada: false,
  entrega_confirmada: null,
  cerrada_en: null,
  ...cambios,
});

const ordenes = (cambios: Partial<Ordenes> = {}): Ordenes => ({
  datos: [orden()],
  pagina: { limite: 50, siguiente_cursor: null, total: 1 },
  totales: { ordenes: 1, monto_estimado_clp: 1234567, lineas_sin_costo: 0 },
  sin_enviar: 0,
  historial: SIN_HISTORIAL,
  consultado_en: "2026-11-26T12:34:00Z",
  ...cambios,
});

const linea = (cambios: Partial<Linea> = {}): Linea => ({
  linea_id: "l1",
  orden_id: O1,
  numero: 12,
  fecha: "2026-11-04",
  proveedor: "Proveedor Sintético",
  sucursal: "Centro",
  estado_texto: "Enviada",
  producto_id: "p1",
  codigo: "00123",
  descripcion: "Perno sintético",
  unidad: "unidad",
  pedido: 10,
  recibido: 4,
  cancelado: 1,
  pendiente: 5,
  recibido_de_mas: 0,
  costo_unitario_clp: 12.5,
  monto_estimado_clp: 125,
  ...cambios,
});

const lineas = (cambios: Partial<Lineas> = {}): Lineas => ({
  datos: [linea()],
  pagina: { limite: 50, siguiente_cursor: null, total: 1 },
  totales: [
    {
      unidad: "unidad",
      pedido: 10,
      recibido: 4,
      cancelado: 1,
      pendiente: 5,
      recibido_de_mas: 0,
    },
  ],
  monto_estimado_clp: 125,
  lineas_sin_costo: 0,
  historial: SIN_HISTORIAL,
  consultado_en: "2026-11-26T12:34:00Z",
  ...cambios,
});

const recepcion = (cambios: Partial<Recepcion> = {}): Recepcion => ({
  recepcion_id: "r1",
  fecha: "2026-11-10",
  numero_documento: "G-100",
  orden_id: O1,
  numero_oc: 12,
  proveedor: "Proveedor Sintético",
  sucursal: "Centro",
  registrada_por: "Persona Sintética",
  productos: 2,
  coincidencias: [],
  ...cambios,
});

const recepciones = (cambios: Partial<Recepciones> = {}): Recepciones => ({
  datos: [recepcion()],
  pagina: { limite: 50, siguiente_cursor: null, total: 1 },
  total_recepciones: 1,
  historial: SIN_HISTORIAL,
  consultado_en: "2026-11-26T12:34:00Z",
  ...cambios,
});

const SIN_FILAS = { limite: 50, siguiente_cursor: null, total: 0 };
const ordenesVacias = (cambios: Partial<Ordenes> = {}) =>
  ordenes({
    datos: [],
    pagina: SIN_FILAS,
    totales: { ordenes: 0, monto_estimado_clp: 0, lineas_sin_costo: 0 },
    ...cambios,
  });
const lineasVacias = (cambios: Partial<Lineas> = {}) =>
  lineas({
    datos: [],
    pagina: SIN_FILAS,
    totales: [],
    monto_estimado_clp: 0,
    ...cambios,
  });
const recepcionesVacias = (cambios: Partial<Recepciones> = {}) =>
  recepciones({
    datos: [],
    pagina: SIN_FILAS,
    total_recepciones: 0,
    ...cambios,
  });

const SUCURSALES = [{ sucursal_id: S1, sucursal: "Centro" }];
const DOS_SUCURSALES = [...SUCURSALES, { sucursal_id: S2, sucursal: "Norte" }];
const PROVEEDORES = [
  { id: V1, nombre: "Proveedor Sintético" },
  { id: V2, nombre: "Otro Sintético" },
];

type Respuesta = Ordenes | Lineas | Recepciones;

function responder(
  datos: Respuesta,
  {
    sucursales = SUCURSALES,
    falla,
  }: { sucursales?: typeof SUCURSALES; falla?: string } = {},
) {
  llamarApi.mockImplementation(async (ruta: string) => {
    if (falla && ruta.startsWith(falla))
      return {
        ok: false,
        estado: 503,
        error: { codigo: "SERVICIO_NO_DISPONIBLE", mensaje: "x" },
      };
    if (ruta.startsWith("/api/v1/datos/frescura"))
      return { ok: true, datos: { sucursales } };
    if (ruta === "/api/v1/proveedores") return { ok: true, datos: PROVEEDORES };
    return { ok: true, datos };
  });
}

async function pagina(
  consulta: Record<string, string | string[]> = {},
): Promise<Document> {
  const html = renderToStaticMarkup(
    await Compras({ searchParams: Promise.resolve(consulta) }),
  );
  return new DOMParser().parseFromString(html, "text/html");
}

const rutas = () => llamarApi.mock.calls.map((c) => c[0] as string);
const texto = (d: Document) => d.body.textContent ?? "";
const enlace = (d: Document, nombre: string) =>
  Array.from(d.querySelectorAll("a")).find((a) => a.textContent === nombre);
const tabla = (d: Document, titulo: string) =>
  d.querySelector(`.tabla-cont[aria-label="${titulo}"]`);
const tarjetas = (d: Document, titulo: string) =>
  d.querySelector(`ul.tarjetas-movil[aria-label="${titulo}"]`);
const encabezados = (d: Document, titulo: string) =>
  Array.from(tabla(d, titulo)?.querySelectorAll("thead th") ?? []).map(
    (c) => c.textContent,
  );
const filas = (d: Document, titulo: string) =>
  Array.from(tabla(d, titulo)?.querySelectorAll("tbody tr") ?? []).map((tr) =>
    Array.from(tr.children).map((c) => c.textContent),
  );
const tarjeta = (d: Document, titulo: string) =>
  Array.from(
    tarjetas(d, titulo)?.querySelector("li")?.querySelectorAll("dd") ?? [],
  ).map((x) => x.textContent);
const conteos = (d: Document) =>
  Array.from(d.querySelectorAll(".conteos > div")).map((x) => [
    x.querySelector("dt")?.textContent,
    x.querySelector("dd")?.textContent,
  ]);
const pestanas = (d: Document) =>
  Array.from(d.querySelectorAll('nav[aria-label="Vistas de compras"] a'));
const parametrosDe = (href: string | null | undefined) =>
  Object.fromEntries(new URL(href ?? "", "https://x").searchParams);

describe("/compras", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    sesion.rol = "administrador";
  });

  it("título, aviso fijo de alcance y fecha de los datos arriba, en hora de Santiago", async () => {
    responder(ordenes());
    const d = await pagina();
    expect(d.querySelector("h1")?.textContent).toBe("Compras hechas en Abasto");
    expect(texto(d)).toContain(ALCANCE);
    expect(texto(d)).toContain("Datos de Abasto al 26-11-2026 a las 09:34.");
  });

  it("en Órdenes se puede buscar un número de una cifra; en las otras vistas, mínimo 2 letras", async () => {
    const valido = (d: Document, valor: string) => {
      const campo = d.querySelector('input[name="q"]');
      const patron = campo?.getAttribute("pattern");
      return (
        (!campo?.hasAttribute("minlength") ||
          valor.length >= Number(campo.getAttribute("minlength"))) &&
        new RegExp(`^(?:${patron})$`).test(valor)
      );
    };
    responder(ordenes());
    let d = await pagina();
    expect(["7", " 7 ", "12", "Aceros"].map((v) => valido(d, v))).toEqual([
      true,
      true,
      true,
      true,
    ]);
    expect(["a", " "].map((v) => valido(d, v))).toEqual([false, false]);
    responder(lineas());
    d = await pagina({ vista: "productos" });
    expect(["7", "a", "ab"].map((v) => valido(d, v))).toEqual([
      false,
      false,
      true,
    ]);
  });

  it("sin filtros abre Órdenes y no inventa un período", async () => {
    responder(ordenes());
    const d = await pagina();
    expect(rutas()).toContain("/api/v1/compras?limite=50");
    expect(
      pestanas(d).map((a) => [
        a.textContent,
        a.getAttribute("href"),
        a.getAttribute("aria-current"),
      ]),
    ).toEqual([
      ["Órdenes", "/compras", "page"],
      ["Productos pedidos", "/compras?vista=productos", null],
      ["Recepciones", "/compras?vista=recepciones", null],
    ]);
    expect(
      d.querySelector('input[name="fecha_desde"]')?.getAttribute("value"),
    ).toBe("");
  });

  it("Órdenes: columnas, enlace a la orden, avisos y la misma información en la tarjeta", async () => {
    responder(
      ordenes({
        datos: [
          orden(),
          orden({
            orden_id: "o2",
            numero: 11,
            estado: "cerrada",
            estado_texto: "Cerrada",
            es_atrasada: true,
            lineas_sin_costo: 2,
            entrega_confirmada: "2026-11-09",
            // De madrugada en UTC todavía es el día anterior en Santiago.
            cerrada_en: "2026-11-20T02:00:00Z",
          }),
          orden({
            orden_id: "o3",
            numero: 10,
            lineas: 2,
            lineas_sin_costo: 2,
            monto_estimado_clp: 0,
          }),
        ],
      }),
    );
    const d = await pagina();
    expect(encabezados(d, "Órdenes")).toEqual([
      "N°",
      "Enviada el",
      "Proveedor",
      "Sucursal de destino",
      "Estado",
      "Productos",
      "Monto pedido estimado (neto)",
      "Confirmada por el proveedor",
      "Cerrada el",
      "Aviso",
    ]);
    const comun = ["04-11-2026", "Proveedor Sintético", "Centro"];
    expect(filas(d, "Órdenes")).toEqual([
      ["12", ...comun, "Enviada", "3", "$1.234.567", "—", "—", "—"],
      [
        "11",
        ...comun,
        "Cerrada",
        "3",
        "$1.234.567",
        "09-11-2026",
        "19-11-2026",
        "Atrasada2 productos sin costo",
      ],
      [
        "10",
        ...comun,
        "Enviada",
        "2",
        "Sin costo",
        "—",
        "—",
        "2 productos sin costo",
      ],
    ]);
    expect(
      tabla(d, "Órdenes")?.querySelector("tbody a")?.getAttribute("href"),
    ).toBe(`/ordenes/${O1}`);
    expect(tarjeta(d, "Órdenes")).toEqual(filas(d, "Órdenes")[0]);
  });

  it("Órdenes: totales de la API, líneas sin costo y los textos de monto estimado y cancelado", async () => {
    responder(
      ordenes({
        totales: {
          ordenes: 1234,
          monto_estimado_clp: 98765432,
          lineas_sin_costo: 7,
        },
      }),
    );
    const d = await pagina();
    expect(conteos(d)).toEqual([
      ["Órdenes", "1.234"],
      ["Monto pedido estimado (neto)", "$98.765.432"],
    ]);
    expect(texto(d)).toContain("7 líneas sin costo no suman en el monto.");
    expect(d.querySelector("details.ayuda")?.textContent).toContain(
      AYUDA_MONTO,
    );
    expect(d.querySelector("details.ayuda")?.textContent).toContain(
      AYUDA_CANCELADO,
    );
  });

  it("sin líneas sin costo no se habla de ellas", async () => {
    responder(ordenes());
    expect(texto(await pagina())).not.toContain("sin costo");
  });

  it("las órdenes sin enviar se cuentan y llevan a Órdenes de compra; con cero no se dice nada", async () => {
    responder(ordenes({ sin_enviar: 4 }));
    const d = await pagina();
    expect(texto(d)).toContain(
      "Tienes 4 órdenes sin enviar. Verlas en Órdenes de compra.",
    );
    expect(enlace(d, "Verlas en Órdenes de compra")?.getAttribute("href")).toBe(
      "/ordenes",
    );
    responder(ordenes());
    expect(texto(await pagina())).not.toContain("sin enviar");
  });

  it("Productos pedidos: columnas, sin costo, recibido de más y tarjeta", async () => {
    responder(
      lineas({
        datos: [
          linea(),
          linea({
            linea_id: "l2",
            codigo: "B-2",
            descripcion: null,
            unidad: "metro",
            pedido: 2.5,
            recibido: 3.0001,
            cancelado: 0,
            pendiente: 0,
            recibido_de_mas: 0.5001,
            costo_unitario_clp: null,
            monto_estimado_clp: null,
          }),
        ],
      }),
    );
    const d = await pagina({ vista: "productos" });
    expect(rutas()).toContain("/api/v1/compras/lineas?limite=50");
    expect(encabezados(d, "Productos pedidos")).toEqual([
      "Código",
      "Producto",
      "N° OC",
      "Enviada el",
      "Proveedor",
      "Sucursal",
      "Unidad",
      "Pedido",
      "Recibido",
      "Cancelado",
      "Pendiente",
      "Costo unitario de la orden",
      "Monto estimado",
    ]);
    const comun = ["12", "04-11-2026", "Proveedor Sintético", "Centro"];
    expect(filas(d, "Productos pedidos")).toEqual([
      [
        "00123",
        "Perno sintético",
        ...comun,
        "unidad",
        "10",
        "4",
        "1",
        "5",
        "$12,5",
        "$125",
      ],
      [
        "B-2",
        "Sin descripción",
        ...comun,
        "metro",
        "2,5",
        "3,0001Recibido de más: 0,5001",
        "0",
        "0",
        "Sin costo",
        "Sin costo",
      ],
    ]);
    expect(tarjeta(d, "Productos pedidos")).toEqual(
      filas(d, "Productos pedidos")[0],
    );
  });

  it("Productos pedidos: totales por unidad de la API, con lo recibido de más, y el monto", async () => {
    responder(
      lineas({
        totales: [
          {
            unidad: "metro",
            pedido: 1000000.0001,
            recibido: 3,
            cancelado: 0,
            pendiente: 1,
            recibido_de_mas: 0.25,
          },
          {
            unidad: "unidad",
            pedido: 10,
            recibido: 4,
            cancelado: 1,
            pendiente: 5,
            recibido_de_mas: 0,
          },
        ],
        monto_estimado_clp: 5000,
        lineas_sin_costo: 1,
      }),
    );
    const d = await pagina({ vista: "productos" });
    expect(encabezados(d, "Totales por unidad")).toEqual([
      "Unidad",
      "Pedido",
      "Recibido",
      "Cancelado",
      "Pendiente",
    ]);
    expect(filas(d, "Totales por unidad")).toEqual([
      ["metro", "1.000.000,0001", "3Recibido de más: 0,25", "0", "1"],
      ["unidad", "10", "4", "1", "5"],
    ]);
    expect(conteos(d)).toEqual([["Monto estimado", "$5.000"]]);
    expect(texto(d)).toContain("1 líneas sin costo no suman en el monto.");
    expect(texto(d)).toContain(AYUDA_MONTO);
    expect(texto(d)).toContain(AYUDA_CANCELADO);
  });

  it("Recepciones sin búsqueda: no hay cantidades ni unidades", async () => {
    responder(
      recepciones({
        datos: [
          recepcion(),
          recepcion({
            recepcion_id: "r2",
            numero_documento: null,
            registrada_por: null,
          }),
        ],
        total_recepciones: 2,
      }),
    );
    const d = await pagina({ vista: "recepciones" });
    expect(rutas()).toContain("/api/v1/recepciones?limite=50");
    expect(encabezados(d, "Recepciones")).toEqual([
      "Fecha",
      "N° documento",
      "N° OC",
      "Proveedor",
      "Sucursal",
      "Registrada por",
      "Productos recibidos",
    ]);
    expect(filas(d, "Recepciones")).toEqual([
      [
        "10-11-2026",
        "G-100",
        "12",
        "Proveedor Sintético",
        "Centro",
        "Persona Sintética",
        "2",
      ],
      [
        "10-11-2026",
        "Sin número",
        "12",
        "Proveedor Sintético",
        "Centro",
        "—",
        "2",
      ],
    ]);
    expect(tarjeta(d, "Recepciones")).toEqual(filas(d, "Recepciones")[0]);
    expect(conteos(d)).toEqual([["Recepciones", "2"]]);
    expect(d.querySelector("details.ayuda")).toBeNull();
    expect(d.querySelector('input[name="estado"]')).toBeNull();
  });

  it("Recepciones al buscar un producto: cantidad y unidad de cada uno que calza, sin sumarlos", async () => {
    responder(
      recepciones({
        datos: [
          recepcion({
            productos: 1,
            coincidencias: [
              {
                producto_id: "p1",
                codigo: "A-1",
                unidad: "metro",
                cantidad: 2.5,
              },
            ],
          }),
          recepcion({
            recepcion_id: "r2",
            coincidencias: [
              {
                producto_id: "p1",
                codigo: "A-1",
                unidad: "metro",
                cantidad: 3,
              },
              {
                producto_id: "p2",
                codigo: "A-2",
                unidad: "unidad",
                cantidad: 4,
              },
            ],
          }),
        ],
      }),
    );
    const d = await pagina({ vista: "recepciones", q: " A- " });
    expect(rutas()).toContain("/api/v1/recepciones?q=A-&limite=50");
    expect(encabezados(d, "Recepciones").slice(-3)).toEqual([
      "Productos recibidos",
      "Cantidad recibida",
      "Unidad",
    ]);
    expect(filas(d, "Recepciones").map((f) => f.slice(-3))).toEqual([
      ["1", "A-1: 2,5", "metro"],
      ["2", "A-1: 3A-2: 4", "metrounidad"],
    ]);
  });

  it("filtros en la URL: van a la API y vuelven marcados en el formulario, sin el cursor", async () => {
    responder(ordenes(), { sucursales: DOS_SUCURSALES });
    const d = await pagina({
      fecha_desde: "2026-10-01",
      fecha_hasta: "2026-11-30",
      proveedor_id: V2,
      sucursal_id: [S1, S2],
      estado: ["enviada", "cerrada"],
      q: "12",
      cursor: "abc",
    });
    expect(
      parametrosDe(rutas().find((r) => r.startsWith("/api/v1/compras?"))),
    ).toEqual({
      fecha_desde: "2026-10-01",
      fecha_hasta: "2026-11-30",
      proveedor_id: V2,
      sucursal_id: `${S1},${S2}`,
      estado: "enviada,cerrada",
      q: "12",
      cursor: "abc",
      limite: "50",
    });
    const formulario = d.querySelector("form.filtros");
    expect([
      formulario?.getAttribute("method"),
      formulario?.getAttribute("action"),
    ]).toEqual(["get", "/compras"]);
    expect(formulario?.querySelector('input[name="cursor"]')).toBeNull();
    expect(
      formulario
        ?.querySelector('input[name="fecha_desde"]')
        ?.getAttribute("value"),
    ).toBe("2026-10-01");
    expect(
      formulario
        ?.querySelector('input[name="fecha_hasta"]')
        ?.getAttribute("type"),
    ).toBe("date");
    expect(
      formulario?.querySelector('select[name="proveedor_id"] option[selected]')
        ?.textContent,
    ).toBe("Otro Sintético");
    expect(
      formulario?.querySelectorAll('input[name="sucursal_id"][checked]'),
    ).toHaveLength(2);
    expect(
      Array.from(
        formulario?.querySelectorAll('input[name="estado"][checked]') ?? [],
      ).map((x) => x.getAttribute("value")),
    ).toEqual(["enviada", "cerrada"]);
    expect(
      Array.from(
        formulario?.querySelectorAll('input[name="estado"]') ?? [],
      ).map((x) => x.parentElement?.textContent),
    ).toEqual([
      "Enviada",
      "Recepción parcial",
      "Cerrada",
      "Cerrada con faltante",
    ]);
    expect(formulario?.querySelector('label[for="q"]')?.textContent).toBe(
      "N° de orden o proveedor",
    );
    expect(formulario?.querySelector('input[name="vista"]')).toBeNull();
  });

  it("cada pestaña conserva en la URL lo que le sirve y vuelve al inicio", async () => {
    responder(lineas());
    const d = await pagina({
      vista: "productos",
      fecha_desde: "2026-10-01",
      proveedor_id: V1,
      sucursal_id: S1,
      estado: "cerrada",
      q: "perno",
      cursor: "abc",
    });
    const comunes = {
      fecha_desde: "2026-10-01",
      proveedor_id: V1,
      sucursal_id: S1,
    };
    const [aOrdenes, aProductos, aRecepciones] = pestanas(d).map((a) =>
      parametrosDe(a.getAttribute("href")),
    );
    // La búsqueda de Órdenes es otra (N° o proveedor); Recepciones no filtra por estado.
    expect(aOrdenes).toEqual({ ...comunes, estado: "cerrada" });
    expect(aProductos).toEqual({
      vista: "productos",
      ...comunes,
      estado: "cerrada",
      q: "perno",
    });
    expect(aRecepciones).toEqual({
      vista: "recepciones",
      ...comunes,
      q: "perno",
    });
    expect(pestanas(d)[1]?.getAttribute("aria-current")).toBe("page");
    expect(
      d
        .querySelector('form.filtros input[type="hidden"][name="vista"]')
        ?.getAttribute("value"),
    ).toBe("productos");
    expect(d.querySelector('label[for="q"]')?.textContent).toBe(
      "Código o nombre",
    );
  });

  it("Recepciones no manda el estado a la API y su búsqueda no pasa a Órdenes", async () => {
    responder(recepciones());
    const d = await pagina({
      vista: "recepciones",
      estado: "cerrada",
      q: "perno",
    });
    expect(rutas()).toContain("/api/v1/recepciones?q=perno&limite=50");
    expect(pestanas(d)[0]?.getAttribute("href")).toBe(
      "/compras?estado=cerrada",
    );
  });

  it("paginación: cuántas se muestran y enlaces con los mismos filtros", async () => {
    responder(
      lineas({ pagina: { limite: 50, siguiente_cursor: "sig", total: 120 } }),
    );
    const d = await pagina({ vista: "productos", q: "perno", cursor: "abc" });
    expect(texto(d)).toContain("Mostrando 1 de 120");
    expect(
      parametrosDe(enlace(d, "Página siguiente")?.getAttribute("href")),
    ).toEqual({ vista: "productos", q: "perno", cursor: "sig" });
    expect(
      parametrosDe(enlace(d, "Volver al inicio")?.getAttribute("href")),
    ).toEqual({ vista: "productos", q: "perno" });
  });

  it("selector de sucursal solo con varias visibles", async () => {
    responder(ordenes());
    expect(
      (await pagina()).querySelector('input[name="sucursal_id"]'),
    ).toBeNull();
    responder(ordenes(), { sucursales: DOS_SUCURSALES });
    expect(
      (await pagina()).querySelectorAll('input[name="sucursal_id"]'),
    ).toHaveLength(2);
  });

  it.each([
    ["ordenes", ordenesVacias(), SIN_COMPRAS, "/ordenes"],
    ["productos", lineasVacias(), SIN_COMPRAS, "/ordenes"],
    ["recepciones", recepcionesVacias(), SIN_RECEPCIONES, undefined],
  ] as const)(
    "%s sin nada: su estado vacío, sin tabla, totales ni filtros",
    async (vista, datos, esperado, destino) => {
      responder(datos);
      const d = await pagina(vista === "ordenes" ? {} : { vista });
      expect(texto(d)).toContain(esperado);
      expect(enlace(d, "Ir a Órdenes de compra")?.getAttribute("href")).toBe(
        destino,
      );
      expect(d.querySelector("table")).toBeNull();
      expect(d.querySelector(".conteos")).toBeNull();
      expect(d.querySelector("form.filtros")).toBeNull();
    },
  );

  it.each([
    ["ordenes", ordenesVacias()],
    ["productos", lineasVacias()],
    ["recepciones", recepcionesVacias()],
  ] as const)("%s con filtros sin resultados", async (vista, datos) => {
    responder(datos);
    const d = await pagina({ vista, proveedor_id: V1 });
    expect(texto(d)).toContain(SIN_FILTRADAS);
    expect(texto(d)).not.toContain("Todavía no hay");
    expect(enlace(d, "Quitar filtros")?.getAttribute("href")).toBe(
      vista === "ordenes" ? "/compras" : `/compras?vista=${vista}`,
    );
    expect(d.querySelector("form.filtros")).not.toBeNull();
  });

  it("historial de Gratis: el texto junto a los totales y el pie del plan", async () => {
    responder(
      ordenes({
        historial: { desde: "2026-09-01", recortado: true, texto: RECORTADO },
      }),
    );
    const d = await pagina();
    expect(texto(d)).toContain(RECORTADO);
    expect(d.querySelector('[data-pie="historial"]')).not.toBeNull();
  });

  it("sin recorte no hay texto ni pie del plan", async () => {
    responder(ordenes());
    const d = await pagina();
    expect(texto(d)).not.toContain("plan");
    expect(d.querySelector('[data-pie="historial"]')).toBeNull();
  });

  it("período entero fuera del plan y sin nada abierto: solo se dice eso", async () => {
    responder(
      ordenesVacias({
        historial: { desde: "2026-09-01", recortado: true, texto: FUERA },
      }),
    );
    const d = await pagina({ fecha_hasta: "2026-08-31" });
    expect(texto(d)).toContain(FUERA);
    expect(texto(d)).not.toContain(SIN_FILTRADAS);
    expect(d.querySelector("table")).toBeNull();
  });

  it("período anterior al corte con órdenes abiertas: se ven, y no se dice que están fuera de lo que muestra el plan", async () => {
    responder(
      ordenes({
        historial: { desde: "2026-09-01", recortado: true, texto: FUERA },
      }),
    );
    const d = await pagina({ fecha_hasta: "2026-08-31" });
    expect(filas(d, "Órdenes")).toHaveLength(1);
    expect(texto(d)).toContain(RECORTADO);
    expect(texto(d)).not.toContain(FUERA);
  });

  it("en Gratis sin nada que mostrar, el estado vacío va con lo que el plan deja fuera", async () => {
    responder(
      ordenesVacias({
        historial: { desde: "2026-09-01", recortado: true, texto: RECORTADO },
      }),
    );
    const d = await pagina();
    expect(texto(d)).toContain(SIN_COMPRAS);
    expect(texto(d)).toContain(RECORTADO);
  });

  it.each(["/api/v1/compras", "/api/v1/datos/frescura", "/api/v1/proveedores"])(
    "si falla %s no hay tabla ni totales",
    async (falla) => {
      responder(ordenes(), { falla });
      const d = await pagina({ proveedor_id: V1 });
      expect(d.querySelector('[role="alert"]')?.textContent).toContain(
        "No pudimos traer los datos. Vuelve a intentarlo.",
      );
      expect(d.querySelector("table")).toBeNull();
      expect(d.querySelector(".conteos")).toBeNull();
      expect(texto(d)).toContain(ALCANCE);
      expect(pestanas(d)).toHaveLength(3);
      expect(enlace(d, "Quitar filtros")).not.toBeUndefined();
    },
  );

  it("por tiempo, pide acotar la consulta", async () => {
    llamarApi.mockImplementation(async () => ({
      ok: false,
      estado: 503,
      error: {
        codigo: "SERVICIO_NO_DISPONIBLE",
        mensaje: "x",
        detalle: { motivo: "tiempo" },
      },
    }));
    const d = await pagina();
    expect(texto(d)).toContain(
      "La consulta tardó demasiado. Elige menos meses o una sola sucursal.",
    );
    expect(d.querySelector("form.filtros")).not.toBeNull();
  });

  it("el Encargado sin sucursales asignadas lo sabe", async () => {
    sesion.rol = "encargado_sucursal";
    responder(ordenesVacias(), { sucursales: [] });
    const d = await pagina();
    expect(texto(d)).toContain(
      "No tienes sucursales asignadas. Pídeselo a un Administrador.",
    );
    expect(texto(d)).not.toContain(SIN_COMPRAS);
  });

  it.each([
    ["ordenes", ordenes({ sin_enviar: 2 })],
    ["productos", lineas()],
    ["recepciones", recepciones()],
  ] as const)(
    "%s es solo lectura: el único botón es el de filtrar y el formulario solo consulta",
    async (vista, datos) => {
      responder(datos);
      const d = await pagina({ vista });
      expect(
        Array.from(d.querySelectorAll("button")).map((b) => b.textContent),
      ).toEqual(["Filtrar"]);
      expect(
        Array.from(d.querySelectorAll("form")).map((f) =>
          f.getAttribute("method"),
        ),
      ).toEqual(["get"]);
    },
  );

  it("mientras carga lo dice", () => {
    const html = renderToStaticMarkup(<Cargando />);
    expect(html).toContain("Compras hechas en Abasto");
    expect(html).toContain('role="status"');
  });
});
