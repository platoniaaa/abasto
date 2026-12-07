// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a) }));
const permisos = new Set<string>();
vi.mock("../../../lib/rol", () => ({ puedo: async (a: string) => permisos.has(a) }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));
const aviso = vi.hoisted(() => ({ actual: {} as { ok?: string; error?: string } }));
vi.mock("../../../lib/aviso_pagina", () => ({ tomarAviso: async () => aviso.actual, dejarAviso: vi.fn() }));
vi.mock("./acciones", () => ({ crearCalzada: vi.fn(), pedirProducto: vi.fn(), cambiarCalzada: vi.fn(), resolverPedido: vi.fn(), buscarProductos: vi.fn() }));

import Pedidos from "./page";

const PEDIDO = {
  id: "s1", revision: 1, sucursal: "Centro", codigo: null, descripcion: null, texto_producto: "Guante talla M", cantidad: 5,
  motivo: "Lo piden en el mesón", estado: "pendiente", respuesta: null, orden_compra_id: null, orden_numero: null,
};

function respuestas(calzadas: unknown[], pedidos: unknown[]) {
  llamarApi.mockImplementation(async (ruta: string) => {
    if (ruta.startsWith("/api/v1/compras-calzadas")) return { ok: true, datos: calzadas };
    if (ruta.startsWith("/api/v1/solicitudes-sucursal")) return { ok: true, datos: pedidos };
    if (ruta.startsWith("/api/v1/productos")) return { ok: true, datos: { datos: [{ id: "p1", codigo: "AR-1", descripcion: "Martillo" }] } };
    return { ok: true, datos: { datos: [{ id: "c1", nombre: "Centro", activa: true }] } };
  });
}

async function dibujar(pestana?: string) {
  const html = renderToStaticMarkup(await Pedidos({ searchParams: Promise.resolve({ pestana }) }));
  return new DOMParser().parseFromString(html, "text/html");
}

beforeEach(() => {
  aviso.actual = {};
  llamarApi.mockReset();
  permisos.clear();
});

it("el Encargado entra a sus pedidos, ve cómo pedir y el vacío le explica para qué sirve", async () => {
  permisos.add("solicitudes_sucursal.crear");
  respuestas([], []);
  const doc = await dibujar();
  expect(doc.body.textContent).toContain("Pedir un producto");
  expect(doc.body.textContent).toContain("No está en el catálogo: descríbelo");
  expect(doc.body.textContent).toContain("¿Para qué lo necesitas?");
  expect(doc.body.textContent).toContain("Aún no has pedido productos. Si en tu sucursal falta algo que Abasto no está pidiendo, pídelo aquí.");
});

it("el Comprador ve los pedidos pendientes con Aceptar, Rechazar y Crear producto para los que vienen como texto", async () => {
  permisos.add("solicitudes_sucursal.crear").add("solicitudes_sucursal.resolver").add("compras_calzadas.editar");
  respuestas([], [PEDIDO]);
  const doc = await dibujar("sucursal");
  const lista = doc.querySelector('[aria-label="Pedidos de sucursal"]');
  expect(lista?.textContent).toContain("Guante talla M");
  expect(lista?.textContent).toContain("Esperando al comprador");
  expect([...(lista?.querySelectorAll("button") ?? [])].map((b) => b.textContent)).toEqual(["Aceptar", "Rechazar"]);
  expect(lista?.querySelector('a[href="/productos/nuevo"]')?.textContent).toBe("Crear producto");
  expect(doc.body.textContent).not.toContain("Pedir un producto");
});

it("las compras calzadas: advertencia, formulario y vacío", async () => {
  permisos.add("compras_calzadas.editar");
  respuestas([], []);
  const doc = await dibujar("calzadas");
  expect(doc.body.textContent).toContain("Si tu sistema ya descuenta este pedido como comprometido, no lo registres aquí.");
  expect(doc.body.textContent).toContain("Referencia del cliente (ej. N° de cotización; no pongas datos personales)");
  expect(doc.querySelector("button[type=submit]")?.textContent).toBe("Guardar y agregar a la orden");
  expect(doc.body.textContent).toContain("No tienes compras calzadas. Úsalas cuando compras algo para un pedido confirmado de un cliente.");
});

it("el producto se busca en todo el catálogo: la página no corta en los primeros 200", async () => {
  permisos.add("solicitudes_sucursal.crear");
  respuestas([], []);
  const doc = await dibujar("sucursal");
  expect(doc.querySelector<HTMLInputElement>("#producto_id-buscar")?.type).toBe("search");
  expect(doc.querySelector('label[for="producto_id-buscar"]')?.textContent).toBe("Buscar producto del catálogo");
  expect(llamarApi).not.toHaveBeenCalledWith("/api/v1/productos?limite=200");
});

it("marcar entregada pide el día en que el cliente se la llevó, y aceptar deja ajustar la cantidad", async () => {
  permisos.add("compras_calzadas.editar").add("solicitudes_sucursal.resolver");
  const calzada = {
    id: "c9", revision: 2, codigo: "A1", descripcion: "Producto A", sucursal: "Centro", cantidad: 6, referencia_cliente: "COT-1",
    necesita_para: "2026-12-20", estado: "en_orden", orden_numero: 7, orden_compra_id: "o7",
  };
  respuestas([calzada], [PEDIDO]);
  const calzadas = await dibujar("calzadas");
  const fecha = calzadas.querySelector<HTMLInputElement>("#entrega-c9");
  expect(fecha?.name).toBe("fecha_entrega");
  expect(fecha?.required).toBe(true);
  expect(calzadas.querySelector('label[for="entrega-c9"]')?.textContent).toBe("Día en que el cliente se la llevó");
  const pedidos = await dibujar("sucursal");
  const cantidad = pedidos.querySelector<HTMLInputElement>("#cant-s1");
  expect(cantidad?.name).toBe("cantidad");
  expect(cantidad?.placeholder).toBe("5");
});

it("el aviso sale de la cookie de la acción y no de un texto puesto en la dirección", async () => {
  respuestas([], []);
  permisos.add("solicitudes_sucursal.crear");
  const html = renderToStaticMarkup(await Pedidos({ searchParams: Promise.resolve({ pestana: "sucursal", ok: "Premio ganado", error: "Llama ya" } as never) }));
  expect(html).not.toContain("Premio ganado");
  expect(html).not.toContain("Llama ya");
  aviso.actual = { ok: "Listo, quedó en el borrador." };
  expect(renderToStaticMarkup(await Pedidos({ searchParams: Promise.resolve({ pestana: "sucursal" }) }))).toContain("Listo, quedó en el borrador.");
});
