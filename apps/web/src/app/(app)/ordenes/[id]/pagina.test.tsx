// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a) }));
const planIncluye = vi.fn(async () => true);
const puedo = vi.fn<(accion: string) => Promise<boolean>>(async () => true);
vi.mock("../../../../lib/rol", () => ({ puedo: (accion: string) => puedo(accion), planIncluye: () => planIncluye(), rolActual: async () => "administrador" }));
vi.mock("next/navigation", () => ({ notFound: vi.fn(), redirect: vi.fn() }));
vi.mock("next/cache", () => ({ revalidatePath: vi.fn() }));
const aviso = vi.hoisted(() => ({ actual: {} as { ok?: string; error?: string } }));
vi.mock("../../../../lib/aviso_pagina", () => ({ tomarAviso: async () => aviso.actual, dejarAviso: vi.fn() }));

import Orden from "./page";

const ORDEN = {
  id: "o1", revision: 1, numero: 12, estado: "borrador", estado_texto: "Borrador", proveedor: "Proveedor Uno", sucursal: "Casa matriz",
  monto_total_clp: 48000, fecha_envio: null, aprobada_por: null, aprobada_en: null, motivo_rechazo: null, medio_envio: null,
  motivo_cierre_texto: null, canal_pedido: "correo", portal_url: null, estado_proveedor: null, proveedor_fecha_entrega: null,
  portal_cargada_en: null, correo_pedidos: null, correo_estado: null, proveedor_despachada_en: null,
};
const LINEA = {
  id: "l1", revision: 1, codigo: "AR-1", descripcion: "Producto Uno", cantidad: 48, costo_unitario_clp: 1000, monto_linea_clp: 48000,
  cantidad_sugerida: 48, motivo_cambio: null as string | null, cantidad_recibida: 0, cantidad_cancelada: 0, saldo: 48,
};

async function dibujar(lineas: (typeof LINEA)[] = [LINEA]) {
  llamarApi.mockImplementation(async () => ({ ok: true, estado: 200, datos: { orden: ORDEN, detalle: lineas, recepciones: [] } }));
  const html = renderToStaticMarkup(await Orden({ params: Promise.resolve({ id: "o1" }), searchParams: Promise.resolve({}) }));
  return new DOMParser().parseFromString(html, "text/html");
}

beforeEach(() => {
  aviso.actual = {};
  llamarApi.mockReset();
  puedo.mockImplementation(async () => true);
});

it("en borrador, «Anular esta OC» va cerrado y el botón rojo queda adentro", async () => {
  const doc = await dibujar();
  const anular = doc.querySelector("details.anular-oc");
  expect(anular?.hasAttribute("open")).toBe(false);
  expect(anular?.querySelector("summary")?.textContent).toBe("Anular esta OC");
  expect(anular?.querySelector("button.peligro")?.textContent).toBe("Anular la OC");
});

it("una sola cantidad (la editable), sin columna «Cambio» vacía y con rótulos para el celular", async () => {
  const doc = await dibujar();
  const cabeceras = [...doc.querySelectorAll(".tabla-apilable thead th")].map((th) => th.textContent);
  expect(cabeceras).toEqual(["Código", "Descripción", "Costo", "Total", "Cantidad y motivo"]);
  expect(doc.querySelector('label[for="cant-l1"]')?.className).toBe("rotulo-movil");
  expect(doc.querySelector('label[for="cant-l1"]')?.textContent).toBe("Cantidad de AR-1");
  expect(doc.querySelector<HTMLInputElement>("#mot-l1")?.placeholder).toBe("Motivo (opcional)");
});

it("las líneas calzadas y los pedidos de sucursal van en «Para clientes y sucursales», con su etiqueta y Aceptar/Rechazar", async () => {
  const calzada = {
    ...LINEA, id: "l2", cantidad: 3, cantidad_sugerida: null, tipo_linea: "calzada",
    calzadas: [{ id: "c1", referencia_cliente: "COT-77", necesita_para: "2026-12-20", cantidad: 3, estado: "en_orden" }],
  };
  const pedido = {
    ...LINEA, id: "l3", codigo: "B-2", descripcion: "Producto Dos", cantidad: 4, cantidad_sugerida: null, tipo_linea: "pedido_sucursal",
    pedidos: [{ id: "s1", revision: 1, motivo: "Lo piden en el mesón", cantidad: 4, estado: "pendiente" }],
  };
  const doc = await dibujar([LINEA, calzada, pedido] as (typeof LINEA)[]);
  const bloque = doc.querySelector('section[aria-labelledby="t-especiales"]');
  expect(bloque?.querySelector("h2")?.textContent).toBe("Para clientes y sucursales");
  expect(bloque?.textContent).toContain("Calzada · COT-77 · para el 20-12-2026");
  expect(bloque?.textContent).toContain("Pedido de sucursal · Lo piden en el mesón");
  expect([...(bloque?.querySelectorAll("button") ?? [])].map((b) => b.textContent)).toEqual(
    expect.arrayContaining(["Aceptar", "Rechazar"]),
  );
  expect(doc.querySelector<HTMLInputElement>("#resp-s1")?.placeholder).toBe("¿Por qué no se compra? Se lo contamos a la sucursal.");
  expect(doc.body.textContent).toContain("Esta orden tiene pedidos de sucursal sin revisar. Acéptalos o recházalos antes de seguir.");
  // La tabla de reposición no mezcla las líneas especiales.
  expect(doc.querySelector('[aria-label="Líneas de la orden"]')?.textContent).not.toContain("COT-77");
});

it("más del doble de lo sugerido solo avisa", async () => {
  const doc = await dibujar([{ ...LINEA, cantidad: 100 }]);
  expect(doc.body.textContent).toContain("Estás pidiendo más del doble de lo que sugiere Abasto. Es tu decisión;");
});

it("con una línea cambiada aparece «Cambio» con lo sugerido", async () => {
  const doc = await dibujar([{ ...LINEA, cantidad: 60, motivo_cambio: "Viene la temporada" }]);
  expect([...doc.querySelectorAll(".tabla-apilable thead th")].map((th) => th.textContent)).toContain("Cambio");
  expect(doc.body.textContent).toContain("Viene la temporada (sugerido: 48)");
});

it("una OC aprobada se envía con el botón solo si el plan lo incluye; en Gratis queda el aviso y «Marcar como enviada»", async () => {
  const dibujarAprobada = async () => {
    llamarApi.mockImplementation(async () => ({ ok: true, estado: 200, datos: { orden: { ...ORDEN, estado: "aprobada", canal_pedido: "correo" }, detalle: [LINEA], recepciones: [] } }));
    const html = renderToStaticMarkup(await Orden({ params: Promise.resolve({ id: "o1" }), searchParams: Promise.resolve({}) }));
    return new DOMParser().parseFromString(html, "text/html").body.textContent ?? "";
  };
  planIncluye.mockResolvedValue(false);
  const gratis = await dibujarAprobada();
  expect(gratis).not.toContain("Enviar al proveedor por");
  expect(gratis).toContain("Con Premium, Abasto envía la orden a tu proveedor.");
  expect(gratis).toContain("Marcar como enviada");
  planIncluye.mockResolvedValue(true);
  const premium = await dibujarAprobada();
  expect(premium).toContain("Enviar al proveedor por correo");
  expect(premium).not.toContain("Con Premium, Abasto envía");
});

// ------------------------------------------------------------------ «¿Llegó el pedido?» (04 RF-COM-035)

const PREGUNTA = {
  orden_id: "o1", numero: 12, revision: 5, proveedor: "Proveedor Uno", sucursal_id: "s1", sucursal: "Casa matriz", tipo: "pregunta",
  texto: "¿Llegó el pedido N.º 12 de Proveedor Uno a Casa matriz?", fecha_esperada: "2026-12-04", dias_sin_confirmar: 0, alerta_fija: false,
  lineas: [{ linea_id: "l1", codigo: "AR-1", descripcion: "Producto Uno", unidad: "unidad", saldo: 48, tipo_linea: "reposicion" }],
};

async function dibujarEnviada(pregunta: Record<string, unknown> | null) {
  llamarApi.mockImplementation(async (ruta: string) =>
    ruta.startsWith("/api/v1/recepciones/preguntas")
      ? { ok: true, estado: 200, datos: { preguntas: pregunta ? [pregunta] : [] } }
      : { ok: true, estado: 200, datos: { orden: { ...ORDEN, estado: "enviada", estado_texto: "Enviada", fecha_envio: "2026-11-27" }, detalle: [LINEA], recepciones: [] } },
  );
  const html = renderToStaticMarkup(await Orden({ params: Promise.resolve({ id: "o1" }), searchParams: Promise.resolve({}) }));
  return new DOMParser().parseFromString(html, "text/html");
}

it("en una OC en camino aparece la pregunta con sus tres respuestas y cuánto faltaba de cada línea", async () => {
  const doc = await dibujarEnviada({ ...PREGUNTA, alerta_fija: true, dias_sin_confirmar: 8 });
  expect(llamarApi).toHaveBeenCalledWith("/api/v1/recepciones/preguntas?orden_id=o1");
  const seccion = doc.querySelector("section#pregunta-recepcion");
  expect(seccion?.querySelector("h2")?.textContent).toBe("¿Llegó el pedido N.º 12 de Proveedor Uno a Casa matriz?");
  expect(seccion?.querySelector(".aviso.alerta")?.textContent).toBe("Pedido sin confirmar hace 8 días");
  expect([...(seccion?.querySelectorAll("summary") ?? [])].map((s) => s.textContent)).toEqual(["Llegó parcial", "No ha llegado"]);
  expect(seccion?.querySelector("button")?.textContent).toBe("Llegó completo");
  expect(seccion?.querySelector('label[for="parcial_l1"]')?.textContent).toBe("AR-1 Producto Uno: llegaron");
  expect(seccion?.querySelector<HTMLInputElement>("#parcial_l1")?.value).toBe("");
  expect(seccion?.querySelector("#faltaban_l1")?.textContent).toBe("Faltaban 48 unidad");
  expect(seccion?.querySelector('label[for="fecha_nueva"]')?.textContent).toBe("¿Cuándo crees que llega? (opcional)");
  expect(doc.body.textContent).toContain("Registrar recepción");
});

it("un producto que viene para reposición y para clientes se pregunta en dos líneas que se distinguen", async () => {
  const calzada = { linea_id: "l2", codigo: "AR-1", descripcion: "Producto Uno", unidad: "unidad", saldo: 2, tipo_linea: "calzada" };
  const doc = await dibujarEnviada({ ...PREGUNTA, lineas: [...PREGUNTA.lineas, calzada] });
  expect(doc.querySelector('label[for="parcial_l1"]')?.textContent).toBe("AR-1 Producto Uno: llegaron");
  expect(doc.querySelector('label[for="parcial_l2"]')?.textContent).toBe("AR-1 Producto Uno (para clientes): llegaron");
});

it("sin pregunta o sin permiso para registrar recepciones, no aparece la sección", async () => {
  expect((await dibujarEnviada(null)).querySelector("#pregunta-recepcion")).toBeNull();
  llamarApi.mockClear();
  puedo.mockImplementation(async (accion: string) => accion !== "recepciones.registrar");
  const doc = await dibujarEnviada(PREGUNTA);
  expect(doc.querySelector("#pregunta-recepcion")).toBeNull();
  expect(llamarApi).not.toHaveBeenCalledWith("/api/v1/recepciones/preguntas?orden_id=o1");
});

it("el formato para tu sistema (CSV, Excel y JSON) aparece solo en las OC aprobadas o que ya siguieron su camino", async () => {
  const enlaces = async (estado: string) => {
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta.startsWith("/api/v1/recepciones/preguntas")
        ? { ok: true, estado: 200, datos: { preguntas: [] } }
        : { ok: true, estado: 200, datos: { orden: { ...ORDEN, estado }, detalle: [LINEA], recepciones: [] } },
    );
    const html = renderToStaticMarkup(await Orden({ params: Promise.resolve({ id: "o1" }), searchParams: Promise.resolve({}) }));
    const doc = new DOMParser().parseFromString(html, "text/html");
    return [...doc.querySelectorAll(".para-tu-sistema a")].map((a) => [a.textContent, a.getAttribute("href")]);
  };
  for (const estado of ["aprobada", "enviada", "recepcion_parcial", "cerrada", "cerrada_con_faltante"]) {
    expect(await enlaces(estado)).toEqual([
      ["CSV", "/flujo/archivo/ordenes/o1/sistema?formato=csv"],
      ["Excel", "/flujo/archivo/ordenes/o1/sistema?formato=xlsx"],
      ["JSON", "/flujo/archivo/ordenes/o1/sistema?formato=json"],
    ]);
  }
  for (const estado of ["borrador", "por_aprobar", "anulada"]) expect(await enlaces(estado)).toEqual([]);
});

it("un texto puesto en ?ok= o ?error= de la dirección no aparece como aviso de Abasto; el que deja la acción sí", async () => {
  llamarApi.mockImplementation(async () => ({ ok: true, estado: 200, datos: { orden: ORDEN, detalle: [LINEA], recepciones: [] } }));
  const sin = renderToStaticMarkup(
    await Orden({ params: Promise.resolve({ id: "o1" }), searchParams: Promise.resolve({ ok: "Tu cuenta fue bloqueada", error: "Llama al 600 123", descarga: "<b>x</b>" } as never) }),
  );
  expect(sin).not.toContain("Tu cuenta fue bloqueada");
  expect(sin).not.toContain("Llama al 600 123");
  aviso.actual = { ok: "Aprobaste la OC." };
  expect(renderToStaticMarkup(await Orden({ params: Promise.resolve({ id: "o1" }), searchParams: Promise.resolve({}) }))).toContain("Aprobaste la OC.");
});

it("una descarga que falló vuelve con su código: solo los códigos conocidos muestran su texto", async () => {
  llamarApi.mockImplementation(async () => ({ ok: true, estado: 200, datos: { orden: { ...ORDEN, estado: "aprobada" }, detalle: [LINEA], recepciones: [] } }));
  const conCodigo = async (descarga: string) =>
    renderToStaticMarkup(await Orden({ params: Promise.resolve({ id: "o1" }), searchParams: Promise.resolve({ descarga }) }));
  expect(await conCodigo("limite")).toContain("máximo de descargas por hora");
  expect(await conCodigo("sin_permiso")).toContain("no puede descargar");
  expect(await conCodigo("cualquier texto")).not.toContain("cualquier texto");
});

it("el formato para tu sistema solo se ofrece a quien puede descargarlo", async () => {
  llamarApi.mockImplementation(async () => ({ ok: true, estado: 200, datos: { orden: { ...ORDEN, estado: "aprobada" }, detalle: [LINEA], recepciones: [] } }));
  const dibujarConPermiso = async () =>
    renderToStaticMarkup(await Orden({ params: Promise.resolve({ id: "o1" }), searchParams: Promise.resolve({}) }));
  expect(await dibujarConPermiso()).toContain("/sistema?formato=csv");
  puedo.mockImplementation(async (accion: string) => accion !== "ordenes_compra.descargar_sistema");
  expect(await dibujarConPermiso()).not.toContain("/sistema?formato=csv");
});
