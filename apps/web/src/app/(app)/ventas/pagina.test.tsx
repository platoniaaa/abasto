// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "../../../api/esquema";

const llamarApi = vi.fn();
const sesion = { rol: "administrador" };
vi.mock("../../../lib/api", () => ({ llamarApi: (ruta: string) => llamarApi(ruta) }));
vi.mock("../../../lib/rol", async () => {
  const { puede } = await vi.importActual<typeof import("../../../lib/permisos")>("../../../lib/permisos");
  return {
    rolActual: async () => sesion.rol,
    puedo: async (accion: Parameters<typeof puede>[0]) => puede(accion, sesion.rol),
  };
});
vi.mock("../../../componentes/app/PieHistorial", () => ({ PieHistorial: () => <p data-pie="historial">pie del plan</p> }));

import Cargando from "./loading";
import Ventas from "./page";

type Salida = components["schemas"]["VentasSalida"];
type Fila = components["schemas"]["FilaVentas"];
type Celda = components["schemas"]["CeldaMes"];
type Resumen = components["schemas"]["ResumenMes"];
type Sucursal = components["schemas"]["FrescuraSucursal"];

const S1 = "11111111-1111-4111-8111-111111111111";
const S2 = "22222222-2222-4222-8222-222222222222";
const P1 = "33333333-3333-4333-8333-333333333333";

const sucursal = (id: string, nombre: string, cambios: Partial<Sucursal> = {}): Sucursal => ({
  sucursal_id: id,
  sucursal: nombre,
  stock_fecha: "2026-11-25",
  stock_atraso_habiles: 0,
  stock_estado: "al_dia",
  ventas_hasta: "2026-11-25",
  ventas_atraso_habiles: 0,
  ventas_estado: "al_dia",
  stock_en_fecha: 8,
  stock_con_foto: 10,
  ventas_ultimo_dia_parcial: false,
  ...cambios,
});

const celda = (mes: string, cambios: Partial<Celda> = {}): Celda => ({
  mes,
  netas: 10,
  devoluciones: 0,
  devoluciones_solo_diarias: false,
  incompleto: false,
  ...cambios,
});

const fila = (cambios: Partial<Fila> = {}): Fila => ({
  producto_id: P1,
  codigo: "00123",
  descripcion: "Perno sintético",
  unidad: "unidad",
  eliminado: false,
  meses: [celda("2026-09"), celda("2026-10"), celda("2026-11", { netas: 4, incompleto: true })],
  netas: 24,
  devoluciones: -1,
  devoluciones_solo_diarias: false,
  ...cambios,
});

const resumen = (mes: string, cambios: Partial<Resumen> = {}): Resumen => ({
  mes,
  sucursal_id: S1,
  sucursal: "Centro",
  sucursal_inactiva: false,
  unidad: "unidad",
  netas: 10,
  devoluciones: 0,
  devoluciones_solo_diarias: false,
  incompleto: false,
  ...cambios,
});

function salida(cambios: Partial<Salida> = {}, sucursales = [sucursal(S1, "Centro")]): Salida {
  return {
    datos: [fila()],
    pagina: { limite: 50, siguiente_cursor: null, total: 1 },
    periodo_desde: "2026-09-01",
    periodo_hasta: "2026-11-30",
    datos_desde: "2026-08-03",
    datos_hasta: "2026-11-25",
    resumen: [resumen("2026-09"), resumen("2026-10"), resumen("2026-11", { netas: 4, incompleto: true })],
    totales: [{ unidad: "unidad", netas: 24, devoluciones: -1, devoluciones_solo_diarias: false }],
    huecos: [],
    hay_mensuales: false,
    historial: { desde: null, recortado: false, texto: null },
    aviso_periodo: null,
    frescura: { calculada_en: "2026-11-26T12:00:00Z", sucursales, sincronizaciones: [], avisos: [] },
    ...cambios,
  };
}

const vacia = (cambios: Partial<Salida> = {}, sucursales = [sucursal(S1, "Centro")]) =>
  salida(
    {
      datos: [],
      pagina: { limite: 50, siguiente_cursor: null, total: 0 },
      totales: [],
      resumen: [resumen("2026-09", { unidad: null, netas: null, devoluciones: null })],
      ...cambios,
    },
    sucursales,
  );

function responder(datos: Salida, visibles = datos.frescura.sucursales) {
  llamarApi.mockImplementation(async (ruta: string) =>
    ruta.startsWith("/api/v1/datos/frescura") ? { ok: true, datos: { ...datos.frescura, sucursales: visibles } } : { ok: true, datos },
  );
}

async function pagina(consulta: Record<string, string | string[]> = {}): Promise<Document> {
  const html = renderToStaticMarkup(await Ventas({ searchParams: Promise.resolve(consulta) }));
  return new DOMParser().parseFromString(html, "text/html");
}

const texto = (d: Document) => d.body.textContent ?? "";
const enlace = (d: Document, nombre: string) => Array.from(d.querySelectorAll("a")).find((a) => a.textContent === nombre);
const tabla = (d: Document, titulo: string) => d.querySelector(`.tabla-cont[aria-label="${titulo}"]`);
const tarjetas = (d: Document, titulo: string) => d.querySelector(`ul.tarjetas-movil[aria-label="${titulo}"]`);
const encabezados = (d: Document, titulo: string) => Array.from(tabla(d, titulo)?.querySelectorAll("thead th") ?? []).map((c) => c.textContent);
const filas = (d: Document, titulo: string) =>
  Array.from(tabla(d, titulo)?.querySelectorAll("tbody tr") ?? []).map((tr) => Array.from(tr.children).map((c) => c.textContent));
const avisos = (d: Document) => Array.from(d.querySelectorAll(".aviso .aviso__texto > div")).map((x) => x.lastChild?.textContent);
const despues = (a: Element, b: Element) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);

describe("/ventas", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    sesion.rol = "administrador";
  });

  it("título, subtítulo, fecha de las ventas por sucursal y lo que se dice siempre", async () => {
    responder(salida({}, [sucursal(S1, "Centro"), sucursal(S2, "Norte", { ventas_hasta: null, ventas_estado: "sin_datos" })]));
    const d = await pagina();
    expect(d.querySelector("h1")?.textContent).toBe("Ventas");
    expect(texto(d)).toContain("Unidades vendidas según tus archivos o tu sistema. No incluye montos en pesos.");
    expect(texto(d)).toContain("Centro: ventas cargadas hasta el 25-11-2026.");
    expect(texto(d)).not.toContain("Norte: ventas cargadas");
    expect(texto(d)).toContain("Ventas cargadas desde el 03-08-2026.");
    expect(texto(d)).toContain("Abasto no puede saber si un archivo traía todos los productos. Un 0 significa que no hay ventas de ese producto en lo cargado.");
  });

  it("el período por defecto lo pone la API: no se le manda ninguno y los campos muestran el que respondió", async () => {
    responder(salida());
    const d = await pagina();
    expect(llamarApi.mock.calls.map((c) => c[0])).toEqual(["/api/v1/ventas?limite=50"]);
    for (const [nombre, rotulo, valor] of [
      ["mes_desde", "Desde mes", "2026-09"],
      ["mes_hasta", "Hasta mes", "2026-11"],
    ] as const) {
      const campo = d.querySelector(`input[name="${nombre}"]`);
      expect(campo?.getAttribute("type")).toBe("month");
      expect(campo?.getAttribute("value")).toBe(valor);
      expect(d.querySelector(`label[for="${campo?.id}"]`)?.textContent).toBe(rotulo);
      // Sin soporte de `month` el navegador deja un campo de texto: el patrón pide el formato que entiende la API.
      const patron = new RegExp(`^(?:${campo?.getAttribute("pattern")})$`, "v");
      expect(patron.test("2026-09")).toBe(true);
      expect(patron.test("09-2026")).toBe(false);
    }
  });

  it("el resumen por mes tiene sus columnas, marca lo incompleto, la sucursal inactiva y no confunde «Sin datos» con 0", async () => {
    responder(
      salida({
        resumen: [
          resumen("2026-09", { netas: 1234.5678, devoluciones: -2.5, devoluciones_solo_diarias: true }),
          resumen("2026-09", { sucursal_id: S2, sucursal: "Vieja", sucursal_inactiva: true, unidad: "metro", netas: 3, devoluciones: null }),
          resumen("2026-10", { unidad: null, netas: null, devoluciones: null, incompleto: true }),
          resumen("2026-11", { unidad: null, netas: 0, devoluciones: 0, incompleto: true }),
        ],
      }),
    );
    const d = await pagina();
    expect(encabezados(d, "Resumen por mes")).toEqual(["Mes", "Sucursal", "Unidad", "Unidades netas", "Devoluciones informadas", "Estado"]);
    expect(filas(d, "Resumen por mes")).toEqual([
      ["septiembre 2026", "Centro", "unidad", "1.234,5678", "-2,5solo ventas diarias", "Completo"],
      ["septiembre 2026", "ViejaSucursal inactiva", "metro", "3", "—", "Completo"],
      ["octubre 2026", "Centro", "—", "Sin datos", "Sin datos", "Incompleto"],
      ["noviembre 2026", "Centro", "—", "0", "0", "Incompleto"],
    ]);
    expect(tarjetas(d, "Resumen por mes")?.querySelectorAll(":scope > li")).toHaveLength(4);
  });

  it("por producto: una columna por mes, `Sin datos`, `incompleto`, devoluciones y producto eliminado, igual en la tarjeta", async () => {
    responder(
      salida({
        datos: [
          fila(),
          fila({
            producto_id: "p2",
            codigo: "B-2",
            descripcion: null,
            unidad: "metro",
            eliminado: true,
            meses: [
              celda("2026-09", { netas: null, devoluciones: null }),
              celda("2026-10", { netas: 0 }),
              celda("2026-11", { netas: null, devoluciones: null, incompleto: true }),
            ],
            netas: 99.9998,
            devoluciones: null,
          }),
          fila({ producto_id: "p3", codigo: "C-3", devoluciones: -0.0001, devoluciones_solo_diarias: true }),
        ],
      }),
    );
    const d = await pagina();
    expect(encabezados(d, "Por producto")).toEqual(["Código", "Producto", "Unidad", "septiembre 2026", "octubre 2026", "noviembre 2026", "Total neto", "Devoluciones"]);
    expect(filas(d, "Por producto")).toEqual([
      ["00123", "Perno sintético", "unidad", "10", "10", "4incompleto", "24", "-1"],
      ["B-2", "Sin descripciónProducto eliminado", "metro", "Sin datos", "0", "Sin datosincompleto", "99,9998", "—"],
      ["C-3", "Perno sintético", "unidad", "10", "10", "4incompleto", "24", "-0,0001solo ventas diarias"],
    ]);
    const tarjeta = tarjetas(d, "Por producto")?.querySelector("li");
    expect(Array.from(tarjeta?.querySelectorAll("dt") ?? []).map((x) => x.textContent)).toEqual(encabezados(d, "Por producto"));
    expect(Array.from(tarjeta?.querySelectorAll("dd") ?? []).map((x) => x.textContent)).toEqual(filas(d, "Por producto")[0]);
  });

  it("los totales van por unidad y son los de la API: la web no suma ni redondea", async () => {
    responder(
      salida({
        totales: [
          { unidad: "metro", netas: 1000000.0001, devoluciones: null, devoluciones_solo_diarias: false },
          { unidad: "unidad", netas: 7, devoluciones: -3.25, devoluciones_solo_diarias: true },
        ],
      }),
    );
    const d = await pagina();
    expect(encabezados(d, "Totales por unidad")).toEqual(["Unidad", "Unidades netas", "Devoluciones"]);
    expect(filas(d, "Totales por unidad")).toEqual([
      ["metro", "1.000.000,0001", "—"],
      ["unidad", "7", "-3,25solo ventas diarias"],
    ]);
  });

  it("mes en curso, huecos e informado por mes salen como avisos antes de la tabla; los solo de stock no", async () => {
    const datos = salida({
      hay_mensuales: true,
      huecos: [
        { sucursal_id: S1, sucursal: "Centro", dias: 2, fechas: ["2026-09-03", "2026-10-07"], mas: 0 },
        { sucursal_id: S2, sucursal: "Norte", dias: 10, fechas: ["2026-09-01"], mas: 9 },
      ],
    });
    datos.frescura.avisos = [
      { codigo: "ventas_dia_parcial", sucursal_id: S1, texto: "Las ventas del 25-11-2026 se cargaron ese mismo día: pueden estar incompletas." },
      { codigo: "stock_atrasado", sucursal_id: S1, texto: "El stock de Centro es del 20-11-2026." },
      { codigo: "sin_stock", sucursal_id: S1, texto: "Todavía no hay stock cargado de Centro." },
      { codigo: "stock_incompleto", sucursal_id: S1, texto: "En Centro, 2 productos no tienen stock." },
      { codigo: "stock_anterior_a_ventas", sucursal_id: S1, texto: "El stock no descuenta lo vendido." },
    ];
    responder(datos);
    const d = await pagina();
    expect(avisos(d)).toEqual([
      "Las ventas del 25-11-2026 se cargaron ese mismo día: pueden estar incompletas.",
      "Noviembre 2026 está en curso: ventas hasta el 25-11-2026. No lo compares con un mes completo.",
      "Centro: 2 días hábiles sin ninguna venta cargada (03-09-2026, 07-10-2026). Puede que no se haya vendido o que falte subirlos.",
      "Norte: 10 días hábiles sin ninguna venta cargada (01-09-2026 y 9 más). Puede que no se haya vendido o que falte subirlos.",
      "Hay ventas informadas por mes: se muestran solo como total del mes.",
    ]);
    expect(d.querySelector(".aviso--atencion, .aviso--exito, .aviso--error")).toBeNull();
    const ultimo = Array.from(d.querySelectorAll(".aviso")).at(-1) as Element;
    expect(despues(ultimo, tabla(d, "Totales por unidad") as Element)).toBe(true);
    expect(enlace(d, "Ir a Cargas")?.getAttribute("href")).toBe("/datos");
  });

  it("un período que ya terminó no habla del mes en curso, ni de huecos o meses informados si no los hay", async () => {
    responder(salida({ periodo_desde: "2026-08-01", periodo_hasta: "2026-10-31" }));
    const d = await pagina({ mes_desde: "2026-08", mes_hasta: "2026-10" });
    expect(d.querySelector(".aviso")).toBeNull();
  });

  it("el mes en curso es el de Santiago a la hora en que respondió la API", async () => {
    const datos = salida();
    // Las 01:00 UTC del 1 de diciembre todavía es 30 de noviembre en Santiago.
    datos.frescura.calculada_en = "2026-12-01T01:00:00Z";
    responder(datos);
    expect(avisos(await pagina())[0]).toContain("Noviembre 2026 está en curso");
  });

  it("en Gratis, el texto del recorte va junto a los totales y se muestra el pie del plan", async () => {
    const recorte = "Totales desde el 01-09-2026. Tu plan muestra los últimos 3 meses.";
    responder(salida({ periodo_desde: "2026-06-01", historial: { desde: "2026-09-01", recortado: true, texto: recorte } }));
    const d = await pagina({ mes_desde: "2026-06", mes_hasta: "2026-11" });
    const parrafo = Array.from(d.querySelectorAll("p")).find((p) => p.textContent === recorte) as Element;
    expect(despues(tabla(d, "Totales por unidad") as Element, parrafo)).toBe(true);
    expect(despues(parrafo, tabla(d, "Resumen por mes") as Element)).toBe(true);
    expect(d.querySelector("[data-pie]")).not.toBeNull();
  });

  it("con varias sucursales y el período recortado se avisa en pantalla", async () => {
    const aviso =
      "Con varias sucursales se muestran hasta 6 meses: de junio 2026 a noviembre 2026. Para ver hasta 12 meses, elige una sucursal.";
    responder(salida({ periodo_desde: "2026-06-01", aviso_periodo: aviso }));
    const d = await pagina({ mes_desde: "2025-12", mes_hasta: "2026-11" });
    const parrafo = Array.from(d.querySelectorAll("p")).find((p) => p.textContent === aviso);
    expect(parrafo?.getAttribute("role")).toBe("status");
  });

  it("sin recorte por sucursales no hay aviso de período", async () => {
    responder(salida());
    const d = await pagina();
    expect(texto(d)).not.toContain("Con varias sucursales");
  });

  it("sin límite de historial no hay pie ni texto de recorte", async () => {
    responder(salida());
    const d = await pagina();
    expect(d.querySelector("[data-pie]")).toBeNull();
    expect(texto(d)).not.toContain("Tu plan muestra");
  });

  it("todo el período fuera del plan: se dice, sin tablas ni otro mensaje", async () => {
    const fuera = "Ese período está fuera de los 3 meses que muestra tu plan. Tus datos siguen guardados.";
    responder(vacia({ periodo_desde: "2026-01-01", periodo_hasta: "2026-03-31", resumen: [], historial: { desde: "2026-09-01", recortado: true, texto: fuera } }));
    const d = await pagina({ mes_desde: "2026-01", mes_hasta: "2026-03", q: "perno" });
    expect(texto(d)).toContain(fuera);
    expect(d.querySelector("table")).toBeNull();
    for (const t of ["No hay ventas cargadas entre", "Ningún producto cumple", "Todavía no hay ventas", "está en curso"]) expect(texto(d)).not.toContain(t);
    expect(d.querySelector("form.filtros")).not.toBeNull();
    expect(d.querySelector("[data-pie]")).not.toBeNull();
  });

  it("sin ventas: quien carga va a Cargas; los demás no tienen el enlace", async () => {
    const nada = () => vacia({ datos_desde: null, datos_hasta: null }, [sucursal(S1, "Centro", { ventas_hasta: null, ventas_estado: "sin_datos" })]);
    responder(nada());
    let d = await pagina();
    expect(texto(d)).toContain("Todavía no hay ventas cargadas.");
    expect(enlace(d, "Subir mis ventas")?.getAttribute("href")).toBe("/datos");
    expect(d.querySelector("table")).toBeNull();
    expect(d.querySelector("form.filtros")).toBeNull();
    expect(texto(d)).not.toContain("Ventas cargadas desde");
    expect(texto(d)).not.toContain("está en curso");
    sesion.rol = "encargado_sucursal";
    d = await pagina();
    expect(texto(d)).toContain("Todavía no hay ventas cargadas.");
    expect(enlace(d, "Subir mis ventas")).toBeUndefined();
  });

  it("si lo cargado es anterior a lo que muestra el plan no se dice que no hay ventas", async () => {
    responder(
      vacia({ datos_desde: null, datos_hasta: null, periodo_desde: "2026-08-01", historial: { desde: "2026-09-01", recortado: true, texto: "x" } }, [
        sucursal(S1, "Centro", { ventas_hasta: "2026-05-04" }),
      ]),
    );
    const d = await pagina({ mes_desde: "2026-08" });
    expect(texto(d)).toContain("No hay ventas cargadas entre 01-09-2026 y 30-11-2026.");
    expect(texto(d)).not.toContain("Todavía no hay ventas cargadas.");
    expect(texto(d)).not.toContain("Tus datos van del");
  });

  it.each<Record<string, string>>([{}, { sucursal_id: S1 }, { q: "perno" }])("un período sin datos dice entre qué fechas hay (%o)", async (consulta) => {
    responder(vacia({ periodo_desde: "2026-01-01", periodo_hasta: "2026-03-31" }));
    const d = await pagina({ mes_desde: "2026-01", mes_hasta: "2026-03", ...consulta });
    expect(texto(d)).toContain("No hay ventas cargadas entre 01-01-2026 y 31-03-2026. Tus datos van del 03-08-2026 al 25-11-2026.");
    expect(texto(d)).not.toContain("Ningún producto cumple");
    expect(d.querySelector("table")).toBeNull();
    expect(d.querySelector("form.filtros")).not.toBeNull();
  });

  it("una búsqueda sin resultados ofrece quitar los filtros", async () => {
    responder(vacia());
    const d = await pagina({ q: "zz" });
    expect(texto(d)).toContain("Ningún producto cumple estos filtros.");
    expect(enlace(d, "Quitar filtros")?.getAttribute("href")).toBe("/ventas");
    expect(texto(d)).not.toContain("No hay ventas cargadas entre");
    expect(d.querySelector("table")).toBeNull();
  });

  it("el Encargado sin sucursales lo sabe", async () => {
    sesion.rol = "encargado_sucursal";
    responder(vacia({ datos_desde: null, datos_hasta: null, resumen: [] }, []));
    const d = await pagina();
    expect(texto(d)).toContain("No tienes sucursales asignadas. Pídeselo a un Administrador.");
    expect(texto(d)).not.toContain("Todavía no hay ventas cargadas.");
    expect(d.querySelector("table")).toBeNull();
  });

  it("los filtros van en la URL, vuelven puestos, y la paginación y el detalle los conservan", async () => {
    const visibles = [sucursal(S1, "Centro"), sucursal(S2, "Norte")];
    responder(salida({ pagina: { limite: 50, siguiente_cursor: "sig.firma", total: 120 } }, visibles));
    const d = await pagina({ mes_desde: "2026-09", mes_hasta: "2026-11", sucursal_id: [S1, S2], q: " perno ", orden: "codigo", cursor: "actual", otro: "x" });
    const comunes = `mes_desde=2026-09&mes_hasta=2026-11&sucursal_id=${S1}%2C${S2}&q=perno&orden=codigo`;
    expect(llamarApi.mock.calls[0]?.[0]).toBe(`/api/v1/ventas?${comunes}&cursor=actual&limite=50`);
    const formulario = d.querySelector("form.filtros") as HTMLFormElement;
    expect([formulario.getAttribute("method"), formulario.getAttribute("action")]).toEqual(["get", "/ventas"]);
    expect(formulario.querySelector('input[name="cursor"]')).toBeNull();
    expect(formulario.querySelector('input[name="q"]')?.getAttribute("value")).toBe("perno");
    expect(formulario.querySelectorAll('input[name="sucursal_id"][checked]')).toHaveLength(2);
    expect(Array.from(formulario.querySelectorAll("select[name=orden] option")).map((o) => [o.getAttribute("value"), o.textContent, o.hasAttribute("selected")])).toEqual([
      ["-netas", "Total neto", false],
      ["codigo", "Código", true],
      ["descripcion", "Nombre", false],
    ]);
    expect(texto(d)).toContain("Mostrando 1 de 120");
    expect(enlace(d, "Página siguiente")?.getAttribute("href")).toBe(`/ventas?${comunes}&cursor=sig.firma`);
    expect(enlace(d, "Volver al inicio")?.getAttribute("href")).toBe(`/ventas?${comunes}`);
    expect(tabla(d, "Por producto")?.querySelector("tbody a")?.getAttribute("href")).toBe(`/ventas/producto?producto_id=${P1}&${comunes}`);
  });

  it("sin período elegido el detalle lleva el que se está viendo, y sin sucursales elegidas no lleva ninguna", async () => {
    responder(salida());
    const d = await pagina();
    expect(tabla(d, "Por producto")?.querySelector("tbody a")?.getAttribute("href")).toBe(`/ventas/producto?producto_id=${P1}&mes_desde=2026-09&mes_hasta=2026-11`);
    expect(d.querySelector("select[name=orden] option[selected]")?.textContent).toBe("Total neto");
  });

  it("con una sola sucursal no hay selector; con varias, solo las visibles aunque se filtre a una", async () => {
    responder(salida());
    let d = await pagina();
    expect(d.querySelector('input[name="sucursal_id"]')).toBeNull();
    expect(llamarApi).toHaveBeenCalledTimes(1);
    llamarApi.mockClear();
    responder(salida(), [sucursal(S1, "Centro"), sucursal(S2, "Norte")]);
    d = await pagina({ sucursal_id: S1 });
    expect(Array.from(d.querySelectorAll('input[name="sucursal_id"]')).map((i) => [i.closest("label")?.textContent, i.hasAttribute("checked")])).toEqual([
      ["Centro", true],
      ["Norte", false],
    ]);
    expect(llamarApi.mock.calls.map((c) => c[0])).toEqual([`/api/v1/ventas?sucursal_id=${S1}&limite=50`, "/api/v1/datos/frescura"]);
  });

  it.each([
    [{ codigo: "SERVICIO_NO_DISPONIBLE", mensaje: "x", detalle: { motivo: "tiempo" } }, "La consulta tardó demasiado. Elige menos meses o una sola sucursal."],
    [{ codigo: "VALIDACION", mensaje: "x" }, "No pudimos traer los datos. Vuelve a intentarlo."],
  ])("si falla (%o) hay una alerta, los filtros siguen puestos y no hay tabla ni totales", async (error, mensaje) => {
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta.startsWith("/api/v1/ventas") ? { ok: false, estado: 503, error } : { ok: true, datos: salida().frescura },
    );
    const d = await pagina({ mes_desde: "2025-01", mes_hasta: "2026-11" });
    expect(d.querySelector('[role="alert"]')?.textContent).toContain(mensaje);
    expect(d.querySelector("table")).toBeNull();
    expect(texto(d)).not.toContain("Mostrando");
    expect(d.querySelector('input[name="mes_desde"]')?.getAttribute("value")).toBe("2025-01");
    expect(enlace(d, "Quitar filtros")?.getAttribute("href")).toBe("/ventas");
  });

  it("si falla la lista de sucursales o la API no responde, tampoco hay resultado parcial", async () => {
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta.startsWith("/api/v1/ventas") ? { ok: true, datos: salida() } : { ok: false, estado: 500, error: { codigo: "ERROR_INTERNO", mensaje: "x" } },
    );
    let d = await pagina({ sucursal_id: S1 });
    expect(d.querySelector('[role="alert"]')).not.toBeNull();
    expect(d.querySelector("table")).toBeNull();
    llamarApi.mockRejectedValue(new TypeError("fetch failed"));
    d = await pagina();
    expect(d.querySelector('[role="alert"]')?.textContent).toContain("No pudimos traer los datos. Vuelve a intentarlo.");
    expect(d.querySelector("table")).toBeNull();
  });

  it("es solo de lectura: el único botón envía los filtros", async () => {
    responder(salida());
    const d = await pagina();
    expect(Array.from(d.querySelectorAll("button")).map((b) => [b.textContent, b.closest("form")?.getAttribute("method")])).toEqual([["Filtrar", "get"]]);
    expect(d.querySelectorAll("form")).toHaveLength(1);
    expect(d.querySelectorAll("[style]")).toHaveLength(0);
  });

  it("mientras carga dice qué pantalla es", () => {
    const html = renderToStaticMarkup(Cargando());
    expect(html).toContain("<h1>Ventas</h1>");
    expect(html).toContain('role="status"');
  });
});
