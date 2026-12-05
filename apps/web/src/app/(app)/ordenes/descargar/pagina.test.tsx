// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const rolActual = vi.fn(async () => "administrador");
vi.mock("../../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a) }));
vi.mock("../../../../lib/rol", () => ({ rolActual: () => rolActual() }));

import DescargarOrdenes from "./page";

async function dibujar(error?: string) {
  llamarApi.mockImplementation(async (ruta: string) =>
    ruta === "/api/v1/sucursales"
      ? { ok: true, datos: { datos: [{ id: "s1", codigo: "S01", nombre: "Casa matriz" }] } }
      : { ok: true, datos: [{ id: "p1", nombre: "Ferretera Demo" }] },
  );
  const html = renderToStaticMarkup(await DescargarOrdenes({ searchParams: Promise.resolve({ error }) }));
  return new DOMParser().parseFromString(html, "text/html");
}

describe("/ordenes/descargar", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    rolActual.mockImplementation(async () => "administrador");
  });

  it("el formulario va directo a la descarga con fechas, sucursal, proveedor y formato", async () => {
    const doc = await dibujar();
    const form = doc.querySelector("form");
    expect(form?.getAttribute("action")).toBe("/flujo/archivo/ordenes/sistema");
    expect(form?.getAttribute("method")).toBe("get");
    expect(doc.querySelector("h1")?.textContent).toBe("Descargar órdenes para tu sistema");
    const desde = doc.querySelector<HTMLInputElement>("#desde")?.getAttribute("value") ?? "";
    const hasta = doc.querySelector<HTMLInputElement>("#hasta")?.getAttribute("value") ?? "";
    expect(desde).toMatch(/^\d{4}-\d{2}-01$/);
    expect(hasta.slice(0, 8)).toBe(desde.slice(0, 8));
    expect([...doc.querySelectorAll("#sucursal_id option")].map((o) => o.textContent)).toEqual(["Todas", "Casa matriz"]);
    expect([...doc.querySelectorAll("#proveedor_id option")].map((o) => o.textContent)).toEqual(["Todos", "Ferretera Demo"]);
    expect([...doc.querySelectorAll("#formato option")].map((o) => o.getAttribute("value"))).toEqual(["csv", "xlsx", "json"]);
    const texto = doc.body.textContent ?? "";
    expect(texto).toContain("No incluye las anuladas ni las que importaste desde tu sistema.");
    expect(texto).toContain("la línea sale igual y se marca en la columna Aviso, que siempre va en el archivo");
    expect(texto).toContain("Hasta 3 meses por descarga.");
    expect(texto).toContain("Cada descarga queda registrada en la auditoría.");
    expect(texto).not.toContain("Solo verás las órdenes de tus sucursales.");
  });

  it("al Encargado le dice que solo ve sus sucursales y muestra el error que trajo la descarga", async () => {
    rolActual.mockImplementation(async () => "encargado_sucursal");
    const doc = await dibujar("sin_ordenes_sucursales");
    expect(doc.body.textContent).toContain("Solo verás las órdenes de tus sucursales.");
    expect(doc.querySelector("[role=alert]")?.textContent).toBe(
      "No hay órdenes aprobadas en ese rango (solo se buscan las de tus sucursales).",
    );
  });

  it("un texto inventado en la dirección no aparece como aviso", async () => {
    const doc = await dibujar("Tu cuenta fue bloqueada. Llama al +56 9 1234 5678");
    expect(doc.querySelector("[role=alert]")).toBeNull();
    expect(doc.body.textContent).not.toContain("bloqueada");
    expect((await dibujar("toString")).querySelector("[role=alert]")).toBeNull();
    expect((await dibujar("limite")).querySelector("[role=alert]")?.textContent).toContain("máximo de descargas por hora");
  });

  it("si no se pueden leer las sucursales o los proveedores, igual se puede bajar todo", async () => {
    llamarApi.mockImplementation(async () => ({ ok: false, error: { mensaje: "x" } }));
    const html = renderToStaticMarkup(await DescargarOrdenes({ searchParams: Promise.resolve({}) }));
    const doc = new DOMParser().parseFromString(html, "text/html");
    expect([...doc.querySelectorAll("#sucursal_id option")].map((o) => o.textContent)).toEqual(["Todas"]);
    expect(doc.querySelector("button[type=submit]")?.textContent).toBe("Descargar");
  });
});
