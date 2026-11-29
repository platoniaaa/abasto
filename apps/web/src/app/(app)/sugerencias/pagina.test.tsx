// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Tablero } from "../tablero";

const llamarApi = vi.fn();
const sesion = { rol: "administrador" };
vi.mock("../../../lib/api", () => ({ llamarApi: (ruta: string) => llamarApi(ruta) }));
vi.mock("../../../lib/rol", async () => {
  const { puede } = await vi.importActual<typeof import("../../../lib/permisos")>("../../../lib/permisos");
  return { rolActual: async () => sesion.rol, puedo: async (accion: Parameters<typeof puede>[0]) => puede(accion, sesion.rol) };
});
vi.mock("../acciones", () => ({ calcular: vi.fn(), armarOrdenes: vi.fn() }));

import Sugerencias, { metadata } from "./page";

const DATOS_VACIOS: Tablero["datos"] = { empresa: "Ferretería", proveedores: 0, productos: 0, ventas: 0, ventas_hasta: null, stock: 0, stock_fecha: null };
const DATOS_LISTOS: Tablero["datos"] = { ...DATOS_VACIOS, proveedores: 3, productos: 120, ventas: 5400, stock: 120 };

function responder(datos: Tablero["datos"]) {
  llamarApi.mockImplementation(async (ruta: string) =>
    ruta === "/api/v1/sugerencias"
      ? { ok: true, estado: 200, datos: { corrida: null, sugerencias: [] }, cabeceras: new Headers() }
      : { ok: true, estado: 200, datos: { datos, semaforo: null }, cabeceras: new Headers() },
  );
}

async function dibujar(datos: Tablero["datos"]) {
  responder(datos);
  return new DOMParser().parseFromString(renderToStaticMarkup(await Sugerencias({ searchParams: Promise.resolve({}) })), "text/html");
}

beforeEach(() => {
  llamarApi.mockReset();
  sesion.rol = "administrador";
});

describe("Sugerencias sin cálculo", () => {
  it("el título de la pestaña es «Sugerencias»", () => {
    expect(metadata.title).toBe("Sugerencias");
  });

  it("sin planillas: Abastín dice qué falta y el único botón lleva a subirlas", async () => {
    const doc = await dibujar(DATOS_VACIOS);
    expect(doc.querySelector(".estado-vacio .globo-abastin__titulo")?.textContent).toBe("Todavía no tengo tus planillas");
    expect(doc.querySelector(".estado-vacio__accion")?.getAttribute("href")).toBe("/datos");
    expect(doc.querySelector(".estado-vacio__accion")?.textContent).toBe("Subir mis planillas");
    expect(doc.querySelectorAll("button")).toHaveLength(0);
  });

  it("con las planillas listas: un solo botón para calcular, junto a Abastín", async () => {
    const doc = await dibujar(DATOS_LISTOS);
    expect(doc.querySelector(".estado-vacio .globo-abastin__titulo")?.textContent).toBe("Tus planillas están listas");
    expect([...doc.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Calcular mis compras"]);
  });

  it("quien no puede calcular sabe a quién pedírselo", async () => {
    sesion.rol = "encargado_sucursal";
    const doc = await dibujar(DATOS_LISTOS);
    expect(doc.body.textContent).toContain("Pídele a un Administrador que calcule tus compras.");
    expect(doc.querySelectorAll("button")).toHaveLength(0);
  });
});

describe("Sugerencias con cálculo", () => {
  it("la acción principal es «Crear OC con todo lo sugerido» (rellena); «Recalcular» queda secundaria", async () => {
    const semaforo = { total: 1, riesgo: 1, en_cero: 0, sobrestock: 0, en_rango: 0, plata_exceso: 0, compra: 1000, productos_compra: 1, proveedores_compra: 1, ya_en_orden: 0, inventario: 0, negativos: 0 };
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta === "/api/v1/sugerencias"
        ? { ok: true, estado: 200, datos: { corrida: { fecha_corte: "2026-11-28", creado_en: "2026-11-28T10:00:00Z" }, sugerencias: [] }, cabeceras: new Headers() }
        : { ok: true, estado: 200, datos: { datos: DATOS_LISTOS, semaforo }, cabeceras: new Headers() },
    );
    const doc = new DOMParser().parseFromString(renderToStaticMarkup(await Sugerencias({ searchParams: Promise.resolve({}) })), "text/html");
    const botones = Object.fromEntries([...doc.querySelectorAll(".encabezado button")].map((b) => [b.textContent, b.className]));
    expect(botones).toEqual({ Recalcular: "btn sec2", "Crear OC con todo lo sugerido": "btn" });
  });
});
