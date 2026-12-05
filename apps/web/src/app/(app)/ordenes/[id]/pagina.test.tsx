// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a) }));
const planIncluye = vi.fn(async () => true);
vi.mock("../../../../lib/rol", () => ({ puedo: async () => true, planIncluye: () => planIncluye(), rolActual: async () => "administrador" }));
vi.mock("next/navigation", () => ({ notFound: vi.fn(), redirect: vi.fn() }));
vi.mock("next/cache", () => ({ revalidatePath: vi.fn() }));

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

beforeEach(() => llamarApi.mockReset());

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
