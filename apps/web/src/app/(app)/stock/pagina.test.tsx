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

import Cargando from "./loading";
import Stock from "./page";

type Salida = components["schemas"]["StockSalida"];
type Fila = components["schemas"]["FilaStock"];
type Sucursal = components["schemas"]["FrescuraSucursal"];

const S1 = "11111111-1111-4111-8111-111111111111";
const S2 = "22222222-2222-4222-8222-222222222222";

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

const fila = (cambios: Partial<Fila> = {}): Fila => ({
  producto_id: "p1",
  codigo: "00123",
  descripcion: "Perno sintético",
  unidad: "unidad",
  sucursal_id: S1,
  sucursal: "Centro",
  stock: 7,
  fecha_stock: "2026-11-25",
  reservado: 2,
  reservado_fecha: "2026-11-25",
  en_camino: 3,
  recibido_despues: 0,
  sale_en_traslado: 0,
  no_vino_en_ultima_carga: false,
  atrasado: false,
  con_ventas_posteriores: false,
  ...cambios,
});

function salida(cambios: Partial<Salida> = {}, sucursales = [sucursal(S1, "Centro")]): Salida {
  return {
    datos: [fila()],
    pagina: { limite: 50, siguiente_cursor: null, total: 1 },
    totales: {
      filas: 1,
      productos: 1,
      en_cero: 0,
      negativos: 0,
      atrasadas: 0,
      sin_dato: 0,
      fecha_min: null,
      fecha_max: null,
      por_unidad: [{ unidad: "unidad", filas: 1, stock: 7, reservado: 2, filas_con_reservado: 1, en_camino: 3, recibido_despues: 0, sale_en_traslado: 0 }],
    },
    frescura: { calculada_en: "2026-11-26T12:00:00Z", sucursales, sincronizaciones: [], avisos: [] },
    eliminados_con_stock: 0,
    productos_sin_datos: 0,
    en_sucursales_inactivas: 0,
    fecha_calculo: null,
    ...cambios,
  };
}

const vacia = (sucursales = [sucursal(S1, "Centro")]) =>
  salida(
    {
      datos: [],
      pagina: { limite: 50, siguiente_cursor: null, total: 0 },
      totales: { filas: 0, productos: 0, en_cero: 0, negativos: 0, atrasadas: 0, sin_dato: 0, fecha_min: null, fecha_max: null, por_unidad: [] },
    },
    sucursales,
  );

function responder(datos: Salida, visibles = datos.frescura.sucursales) {
  llamarApi.mockImplementation(async (ruta: string) =>
    ruta.startsWith("/api/v1/datos/frescura") ? { ok: true, datos: { ...datos.frescura, sucursales: visibles } } : { ok: true, datos },
  );
}

async function pagina(consulta: Record<string, string | string[]> = {}): Promise<Document> {
  const html = renderToStaticMarkup(await Stock({ searchParams: Promise.resolve(consulta) }));
  return new DOMParser().parseFromString(html, "text/html");
}

const texto = (d: Document) => d.body.textContent ?? "";
const enlace = (d: Document, nombre: string) => Array.from(d.querySelectorAll("a")).find((a) => a.textContent === nombre);
const tabla = (d: Document, titulo: string) => d.querySelector(`.tabla-cont[aria-label="${titulo}"]`);
const tarjetas = (d: Document, titulo: string) => d.querySelector(`ul.tarjetas-movil[aria-label="${titulo}"]`);
const celdas = (d: Document) => Array.from(tabla(d, "Stock por producto")?.querySelectorAll("tbody tr:first-child > *") ?? []).map((c) => c.textContent);
const encabezados = (d: Document) => Array.from(tabla(d, "Stock por producto")?.querySelectorAll("thead th") ?? []).map((c) => c.textContent);

describe("/stock", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    sesion.rol = "administrador";
  });

  it("título, subtítulo, fecha de los datos con su cobertura, ayuda y nota de Sugerencias", async () => {
    responder(salida({ fecha_calculo: "2026-11-24" }));
    const d = await pagina();
    expect(d.querySelector("h1")?.textContent).toBe("Stock");
    expect(texto(d)).toContain("Lo que informó tu sistema. Abasto lo muestra; los cambios se hacen allá.");
    expect(texto(d)).toContain("Centro: stock del 25-11-2026 (8 de 10 productos con stock de esa fecha).");
    expect(texto(d)).toContain("Sugerencias usa el cálculo del 24-11-2026; aquí ves la última carga.");
    expect(d.querySelector("details.ayuda summary")?.textContent).toBe("¿Qué es cada número?");
    expect(d.querySelector("details.ayuda p")?.textContent).toBe(
      "Stock es lo que informó tu sistema. Algunos sistemas, como Bsale, pueden informar el stock disponible, ya descontado lo reservado. Reservado son las unidades que tu archivo marcó como comprometidas. En camino es lo pedido o en traslado que todavía no llega. Recibido después del stock ya llegó según Abasto y tu stock aún no lo cuenta; lo recibido el mismo día del stock se considera incluido. Sugerencias descuenta lo reservado y lo que sale en traslado, y junta los productos reemplazados: por eso su número puede ser distinto.",
    );
    expect(llamarApi.mock.calls[0]?.[0]).toBe("/api/v1/stock?limite=50");
  });

  it("sin cálculo no hay nota de Sugerencias", async () => {
    responder(salida());
    expect(texto(await pagina())).not.toContain("Sugerencias usa el cálculo");
  });

  it("la fecha del stock va en la tabla y en la tarjeta del teléfono, con los mismos datos", async () => {
    responder(salida({ datos: [fila({ fecha_stock: "2026-11-20" })] }));
    const d = await pagina();
    expect(encabezados(d)).toEqual(["Código", "Producto", "Stock", "Reservado", "En camino", "Recibido después del stock", "Sale en traslado", "Unidad", "Fecha del stock", "Avisos"]);
    expect(celdas(d)).toEqual(["00123", "Perno sintético", "7", "2del 25-11-2026", "3", "0", "0", "unidad", "20-11-2026", "—"]);
    const tarjeta = tarjetas(d, "Stock por producto")?.querySelector("li");
    expect(Array.from(tarjeta?.querySelectorAll("dt") ?? []).map((x) => x.textContent)).toEqual(encabezados(d));
    expect(Array.from(tarjeta?.querySelectorAll("dd") ?? []).map((x) => x.textContent)).toEqual(celdas(d));
    expect(tabla(d, "Stock por producto")?.querySelector("caption")?.textContent).toBe("Stock por producto");
    expect(tabla(d, "Stock por producto")?.getAttribute("tabindex")).toBe("0");
  });

  it("en el teléfono cada grupo de tarjetas lleva su título a la vista, sin repetirlo al lector de pantalla", async () => {
    responder(salida());
    const d = await pagina();
    for (const titulo of ["Totales por unidad", "Stock por producto"]) {
      const visible = tarjetas(d, titulo)?.previousElementSibling;
      expect(visible?.className).toBe("tarjetas-titulo");
      expect(visible?.textContent).toBe(titulo);
      expect(visible?.getAttribute("aria-hidden")).toBe("true");
    }
  });

  it("el navegador no deja buscar menos de 2 letras aunque vengan rodeadas de espacios", async () => {
    responder(salida());
    const campo = (await pagina()).querySelector("input#q");
    expect(campo?.getAttribute("minlength")).toBe("2");
    expect(campo?.getAttribute("title")).toBe("mínimo 2 letras");
    // Así evalúa el navegador `pattern`: la expresión completa, con la marca `v`.
    const patron = new RegExp(`^(?:${campo?.getAttribute("pattern")})$`, "v");
    for (const corta of ["a", "  a", "a  ", "  a  ", "   "]) expect(patron.test(corta), `«${corta}»`).toBe(false);
    for (const valida of ["ab", "  ab ", "a b", "00123", "ñu", "perno 1/2"]) expect(patron.test(valida), `«${valida}»`).toBe(true);
  });

  it("«Sin dato» no es 0; sin foto lo recibido es «—»; sin descripción se dice", async () => {
    responder(
      salida({
        datos: [fila({ descripcion: null, stock: null, fecha_stock: null, reservado: null, reservado_fecha: null, recibido_despues: null, en_camino: 0 })],
      }),
    );
    const d = await pagina();
    expect(celdas(d)).toEqual(["00123", "Sin descripción", "Sin dato", "Sin dato", "0", "—", "0", "unidad", "Sin dato", "Sin dato de stock"]);
  });

  it("negativos con signo, decimales completos y cada aviso de la fila", async () => {
    responder(
      salida({
        datos: [
          fila({
            stock: -1234.5678,
            fecha_stock: "2026-11-02",
            reservado_fecha: "2026-11-02",
            no_vino_en_ultima_carga: true,
            atrasado: true,
            con_ventas_posteriores: true,
          }),
        ],
      }),
    );
    const d = await pagina();
    expect(celdas(d)[2]).toBe("-1.234,5678");
    expect(celdas(d)[3]).toBe("2");
    expect(Array.from(tabla(d, "Stock por producto")?.querySelectorAll("tbody td li") ?? []).map((x) => x.textContent)).toEqual([
      "Stock negativo: revísalo en tu sistema",
      "No vino en la última carga: es del 02-11-2026",
      "Fecha atrasada",
      "Hay ventas posteriores a este stock",
    ]);
  });

  it("los avisos de stock y de sincronización salen antes de la tabla, con el componente de aviso; los solo de ventas no", async () => {
    const avisos = [
      ["sin_stock", "Todavía no hay stock cargado de Norte."],
      ["stock_atrasado", "El stock de Centro es del 20-11-2026 (faltan 4 días hábiles). Lo que ves puede haber cambiado."],
      ["stock_incompleto", "En Centro, 2 productos no tienen stock del 20-11-2026: ves su último dato con su fecha."],
      ["stock_anterior_a_ventas", "El stock de Centro es del 20-11-2026 y hay ventas hasta el 25-11-2026: el stock no descuenta lo vendido después del 20-11-2026."],
      ["sincronizacion_parcial", "La última sincronización con Conector (25-11-2026 10:00) quedó incompleta: pueden faltar datos. Todavía no hay ninguna completa."],
      ["sincronizacion_fallida", "La última sincronización con Conector (25-11-2026 11:00) falló. Ves lo que había antes."],
      ["sincronizacion_mapeo", "Llegó un archivo de Conector con columnas que Abasto no reconoce: no se cargó."],
      ["sincronizacion_pausada", "La sincronización con Conector está pausada."],
    ] as const;
    const deVentas = [
      ["ventas_atrasadas", "Las ventas de Centro llegan hasta el 20-11-2026."],
      ["ventas_dia_parcial", "Las ventas del 25-11-2026 se cargaron ese mismo día: pueden estar incompletas."],
      ["sin_ventas", "Todavía no hay ventas cargadas de Norte."],
    ] as const;
    const datos = salida();
    datos.frescura.avisos = [...avisos, ...deVentas].map(([codigo, t]) => ({ codigo, sucursal_id: S1, texto: t }));
    responder(datos);
    const d = await pagina();
    const pintados = Array.from(d.querySelectorAll(".aviso.aviso--info"));
    // Verde, ámbar y rojo quedan para el estado del stock (2.2).
    expect(d.querySelector(".aviso--atencion, .aviso--exito, .aviso--error")).toBeNull();
    expect(pintados.map((a) => a.querySelector(".aviso__texto > div")?.lastChild?.textContent)).toEqual(avisos.map(([, t]) => t));
    for (const a of pintados) expect(a.querySelector(".aviso__icono")).not.toBeNull();
    for (const [, t] of deVentas) expect(texto(d)).not.toContain(t);
    const primero = pintados[0] as Element;
    expect(primero.compareDocumentPosition(tabla(d, "Stock por producto") as Element) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(enlace(d, "Ir a Cargas")?.getAttribute("href")).toBe("/datos");
    expect(enlace(d, "Ver integraciones")?.getAttribute("href")).toBe("/configuracion/integraciones");
  });

  it("sin avisos de sincronización no hay enlace al conector", async () => {
    const datos = salida();
    datos.frescura.avisos = [{ codigo: "sin_stock", sucursal_id: S1, texto: "Todavía no hay stock cargado de Centro." }];
    responder(datos);
    const d = await pagina();
    expect(enlace(d, "Ir a Cargas")).toBeDefined();
    expect(enlace(d, "Ver integraciones")).toBeUndefined();
  });

  it("el Encargado no tiene enlace a Cargas ni al conector: se le dice a quién pedirlo", async () => {
    sesion.rol = "encargado_sucursal";
    const datos = salida();
    datos.frescura.avisos = [{ codigo: "sincronizacion_pausada", sucursal_id: null, texto: "La sincronización con Conector está pausada." }];
    responder(datos);
    const d = await pagina();
    expect(texto(d)).toContain("Pide a quien carga los datos que los actualice.");
    expect(enlace(d, "Ir a Cargas")).toBeUndefined();
    expect(enlace(d, "Ver integraciones")).toBeUndefined();
  });

  it("sin avisos no hay llamada a actualizar", async () => {
    responder(salida());
    const d = await pagina();
    expect(d.querySelector(".aviso")).toBeNull();
    expect(enlace(d, "Ir a Cargas")).toBeUndefined();
    expect(texto(d)).not.toContain("Pide a quien carga");
  });

  it("el resumen muestra los conteos y las sumas por unidad que manda la API, sin sumar nada", async () => {
    responder(
      salida({
        totales: {
          filas: 90,
          productos: 60,
          en_cero: 5,
          negativos: 4,
          atrasadas: 3,
          sin_dato: 2,
          fecha_min: "2026-10-01",
          fecha_max: "2026-11-02",
          por_unidad: [
            { unidad: "metro", filas: 50, stock: 12.341, reservado: 1.5, filas_con_reservado: 20, en_camino: 8, recibido_despues: 2, sale_en_traslado: 1 },
            { unidad: "unidad", filas: 40, stock: null, reservado: null, filas_con_reservado: 0, en_camino: 6, recibido_despues: 0, sale_en_traslado: 0 },
          ],
        },
        eliminados_con_stock: 7,
        productos_sin_datos: 8,
        en_sucursales_inactivas: 9,
      }),
    );
    const d = await pagina();
    const conteos = Array.from(d.querySelectorAll("dl.conteos > div")).map((x) => [x.querySelector("dt")?.textContent, x.querySelector("dd")?.textContent]);
    expect(conteos).toEqual([
      ["Productos distintos", "60"],
      ["Filas", "90"],
      ["En cero", "5"],
      ["Negativos", "4"],
      ["Atrasadas", "3"],
      ["Sin dato", "2"],
    ]);
    const filas = Array.from(tabla(d, "Totales por unidad")?.querySelectorAll("tbody tr") ?? []).map((tr) => Array.from(tr.children).map((c) => c.textContent));
    expect(filas).toEqual([
      ["metro", "12,341", "1,5Reservado suma solo 20 de 50 filas que lo informan.", "8", "2", "1"],
      ["unidad", "Sin dato", "Sin datoReservado suma solo 0 de 40 filas que lo informan.", "6", "—", "0"],
    ]);
    expect(tarjetas(d, "Totales por unidad")?.querySelectorAll(":scope > li")).toHaveLength(2);
    for (const t of [
      "Incluye 3 filas con fecha atrasada (del 01-10-2026 al 02-11-2026) y 4 negativas.",
      "2 filas sin dato de stock no están en la suma.",
      "7 productos eliminados con stock no se muestran.",
      "8 productos no tienen ninguna venta ni stock cargado y no aparecen aquí.",
      "9 filas de sucursales inactivas no se muestran.",
    ])
      expect(texto(d)).toContain(t);
  });

  it("las notas en cero no se escriben; con negativos y sin atrasadas no inventa fechas", async () => {
    responder(salida());
    let d = await pagina();
    for (const t of ["Incluye ", "no están en la suma", "no se muestran", "no aparecen aquí", "Reservado suma solo"]) expect(texto(d)).not.toContain(t);
    const datos = salida();
    datos.totales.negativos = 2;
    responder(datos);
    d = await pagina();
    expect(texto(d)).toContain("Incluye 0 filas con fecha atrasada y 2 negativas.");
  });

  it("con una sola sucursal visible no hay selector ni columna", async () => {
    responder(salida());
    const d = await pagina();
    expect(d.querySelector('input[name="sucursal_id"]')).toBeNull();
    expect(encabezados(d)).not.toContain("Sucursal");
    expect(llamarApi).toHaveBeenCalledTimes(1);
  });

  it("con varias hay selección múltiple solo con las visibles y columna Sucursal, también al filtrar a una", async () => {
    const visibles = [sucursal(S1, "Centro"), sucursal(S2, "Norte", { stock_fecha: null, stock_estado: "sin_datos", stock_en_fecha: 0, stock_con_foto: 0 })];
    responder(salida({}, visibles));
    let d = await pagina();
    const opciones = () =>
      Array.from(d.querySelectorAll('input[name="sucursal_id"]')).map((i) => [i.getAttribute("value"), i.hasAttribute("checked"), i.closest("label")?.textContent]);
    expect(opciones()).toEqual([
      [S1, false, "Centro"],
      [S2, false, "Norte"],
    ]);
    expect(encabezados(d)).toContain("Sucursal");
    expect(texto(d)).not.toContain("Norte: stock del");
    expect(llamarApi).toHaveBeenCalledTimes(1);

    llamarApi.mockClear();
    responder(salida({}, [sucursal(S1, "Centro")]), visibles);
    d = await pagina({ sucursal_id: S1 });
    expect(opciones()).toEqual([
      [S1, true, "Centro"],
      [S2, false, "Norte"],
    ]);
    expect(encabezados(d)).toContain("Sucursal");
    expect(llamarApi.mock.calls.map((c) => c[0])).toEqual([`/api/v1/stock?sucursal_id=${S1}&limite=50`, "/api/v1/datos/frescura"]);
  });

  it("los filtros van en la URL, vuelven puestos y la página siguiente los conserva", async () => {
    const visibles = [sucursal(S1, "Centro"), sucursal(S2, "Norte")];
    responder(salida({ pagina: { limite: 50, siguiente_cursor: "sig.firma", total: 120 } }, visibles));
    const d = await pagina({ sucursal_id: [S1, S2], q: " perno ", situacion: ["cero", "negativo"], orden: "fecha_stock", cursor: "actual", otro: "x" });
    expect(llamarApi.mock.calls[0]?.[0]).toBe(`/api/v1/stock?sucursal_id=${S1}%2C${S2}&q=perno&situacion=cero%2Cnegativo&orden=fecha_stock&cursor=actual&limite=50`);
    const formulario = d.querySelector("form.filtros") as HTMLFormElement;
    expect(formulario.getAttribute("method")).toBe("get");
    expect(formulario.getAttribute("action")).toBe("/stock");
    expect(formulario.querySelector('input[name="cursor"]')).toBeNull();
    const q = formulario.querySelector('input[name="q"]');
    expect([q?.getAttribute("value"), q?.getAttribute("minlength"), formulario.querySelector(`label[for="${q?.id}"]`)?.textContent]).toEqual(["perno", "2", "Código o nombre"]);
    expect(
      Array.from(formulario.querySelectorAll('input[name="situacion"]')).map((i) => [i.getAttribute("value"), i.hasAttribute("checked"), i.closest("label")?.textContent]),
    ).toEqual([
      ["cero", true, "Solo en cero"],
      ["negativo", true, "Solo negativos"],
      ["atrasado", false, "Solo con fecha atrasada"],
      ["sin_dato", false, "Sin dato de stock"],
    ]);
    expect(Array.from(formulario.querySelectorAll("select[name=orden] option")).map((o) => [o.getAttribute("value"), o.textContent, o.hasAttribute("selected")])).toEqual([
      ["codigo", "Código", false],
      ["descripcion", "Nombre", false],
      ["fecha_stock", "Fecha del stock", true],
    ]);
    const base = `/stock?sucursal_id=${S1}%2C${S2}&q=perno&situacion=cero%2Cnegativo&orden=fecha_stock`;
    expect(texto(d)).toContain("Mostrando 1 de 120");
    expect(enlace(d, "Página siguiente")?.getAttribute("href")).toBe(`${base}&cursor=sig.firma`);
    expect(enlace(d, "Volver al inicio")?.getAttribute("href")).toBe(base);
  });

  it("en la primera y única página no hay enlaces de paginación", async () => {
    responder(salida());
    const d = await pagina();
    expect(texto(d)).toContain("Mostrando 1 de 1");
    expect(enlace(d, "Página siguiente")).toBeUndefined();
    expect(enlace(d, "Volver al inicio")).toBeUndefined();
  });

  it("sin productos ni stock: quien carga va a Cargas; los demás lo piden", async () => {
    responder(vacia());
    let d = await pagina();
    expect(texto(d)).toContain("Todavía no hay stock cargado.");
    expect(enlace(d, "Subir mi stock")?.getAttribute("href")).toBe("/datos");
    expect(d.querySelector("table")).toBeNull();
    sesion.rol = "encargado_sucursal";
    d = await pagina();
    expect(texto(d)).toContain("Pide a quien carga los datos que suba el stock.");
    expect(enlace(d, "Subir mi stock")).toBeUndefined();
  });

  it.each<Record<string, string>>([{ q: "zz" }, { situacion: "cero" }, { sucursal_id: S1 }])("con el filtro %o sin resultados ofrece quitarlos", async (consulta) => {
    responder(vacia());
    const d = await pagina(consulta);
    expect(texto(d)).toContain("Ningún producto cumple estos filtros.");
    expect(enlace(d, "Quitar filtros")?.getAttribute("href")).toBe("/stock");
    expect(texto(d)).not.toContain("Todavía no hay stock cargado.");
    expect(d.querySelector("table")).toBeNull();
  });

  it("el Encargado sin sucursales lo sabe", async () => {
    sesion.rol = "encargado_sucursal";
    responder(vacia([]));
    const d = await pagina();
    expect(texto(d)).toContain("No tienes sucursales asignadas. Pídeselo a un Administrador.");
    expect(texto(d)).not.toContain("Todavía no hay stock cargado.");
    expect(d.querySelector("table")).toBeNull();
  });

  it.each([
    [{ codigo: "SERVICIO_NO_DISPONIBLE", mensaje: "x", detalle: { servicio: "base", motivo: "tiempo" } }, "La consulta tardó demasiado. Elige menos meses o una sola sucursal."],
    [{ codigo: "SERVICIO_NO_DISPONIBLE", mensaje: "x", detalle: { servicio: "base" } }, "No pudimos traer los datos. Vuelve a intentarlo."],
    [{ codigo: "NO_ENCONTRADO", mensaje: "x" }, "No pudimos traer los datos. Vuelve a intentarlo."],
  ])("si falla (%o) hay una alerta y no se muestra tabla ni totales", async (error, mensaje) => {
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta.startsWith("/api/v1/stock") ? { ok: false, estado: 503, error } : { ok: true, datos: salida().frescura },
    );
    const d = await pagina();
    expect(d.querySelector('[role="alert"]')?.textContent).toContain(mensaje);
    expect(d.querySelector("table")).toBeNull();
    expect(d.querySelector("dl")).toBeNull();
    expect(texto(d)).not.toContain("Mostrando");
    expect(d.querySelector("form.filtros")).not.toBeNull();
    expect(enlace(d, "Quitar filtros")).toBeUndefined();
  });

  it("tras una consulta que tardó, se puede elegir una sola sucursal", async () => {
    const frescura = salida({}, [sucursal(S1, "Centro"), sucursal(S2, "Norte")]).frescura;
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta.startsWith("/api/v1/stock")
        ? { ok: false, estado: 503, error: { codigo: "SERVICIO_NO_DISPONIBLE", mensaje: "x", detalle: { servicio: "base", motivo: "tiempo" } } }
        : { ok: true, datos: frescura },
    );
    const d = await pagina();
    expect(d.querySelectorAll('input[name="sucursal_id"]')).toHaveLength(2);
  });

  it("si falla con filtros puestos, deja quitarlos", async () => {
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta.startsWith("/api/v1/stock") ? { ok: false, estado: 422, error: { codigo: "CURSOR_INVALIDO", mensaje: "x" } } : { ok: true, datos: salida().frescura },
    );
    const d = await pagina({ cursor: "viejo" });
    expect(enlace(d, "Quitar filtros")?.getAttribute("href")).toBe("/stock");
  });

  it("si la API no responde, o falla la lista de sucursales, tampoco se muestra un resultado parcial", async () => {
    llamarApi.mockRejectedValue(new TypeError("fetch failed"));
    let d = await pagina();
    expect(d.querySelector('[role="alert"]')?.textContent).toContain("No pudimos traer los datos. Vuelve a intentarlo.");
    expect(d.querySelector("table")).toBeNull();
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta.startsWith("/api/v1/stock") ? { ok: true, datos: salida() } : { ok: false, estado: 500, error: { codigo: "ERROR_INTERNO", mensaje: "x" } },
    );
    d = await pagina({ sucursal_id: S1 });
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
    expect(html).toContain("<h1>Stock</h1>");
    expect(html).toContain('role="status"');
  });
});
