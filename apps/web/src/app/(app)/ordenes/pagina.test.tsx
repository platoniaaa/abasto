// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const puedo = vi.fn(async (accion: string) => accion.length > 0);
vi.mock("../../../lib/api", () => ({ llamarApi: (ruta: string) => llamarApi(ruta) }));
vi.mock("../../../lib/rol", () => ({ puedo: (accion: string) => puedo(accion) }));
vi.mock("../../../componentes/app/PieHistorial", () => ({ PieHistorial: () => null }));
const aviso: { actual: { ok?: string; error?: string } } = { actual: {} };
vi.mock("../../../lib/aviso_pagina", () => ({ tomarAviso: async (ruta: string) => (ruta === "/ordenes" ? aviso.actual : {}) }));

import Ordenes from "./page";

const orden = (id: string, numero: number, estado: string) => ({
  id, numero, estado, estado_texto: estado, proveedor: `Proveedor ${numero}`, sucursal: "Casa matriz", monto_total_clp: 1000, lineas: 1,
});

let ancla: string | null = null;

async function dibujar(preguntas: string[]) {
  llamarApi.mockImplementation(async (ruta: string) =>
    ruta === "/api/v1/ordenes"
      ? { ok: true, estado: 200, datos: [orden("oc-1", 1, "enviada"), orden("oc-2", 2, "recepcion_parcial"), orden("oc-3", 3, "cerrada")] }
      : { ok: true, estado: 200, datos: { preguntas: preguntas.map((orden_id) => ({ orden_id })) } },
  );
  const doc = new DOMParser().parseFromString(renderToStaticMarkup(await Ordenes()), "text/html");
  ancla = doc.querySelector("#por-confirmar caption")?.textContent ?? null;
  return [...doc.querySelectorAll("table")].map((t) => ({
    titulo: t.querySelector("caption")?.textContent,
    ordenes: [...t.querySelectorAll("tbody th a")].map((a) => a.getAttribute("href")),
  }));
}

describe("04 RF-COM-035 · Órdenes marca los pedidos por confirmar", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    puedo.mockResolvedValue(true);
    aviso.actual = {};
  });

  it("las OC con la pregunta de hoy van en su propio grupo, arriba de «Por recibir»", async () => {
    expect(await dibujar(["oc-2"])).toEqual([
      { titulo: "Confirma si llegaron", ordenes: ["/ordenes/oc-2"] },
      { titulo: "Por recibir", ordenes: ["/ordenes/oc-1"] },
      { titulo: "Todas las demás", ordenes: ["/ordenes/oc-3"] },
    ]);
    // «Los ves en Órdenes» (Inicio) lleva a este grupo por su ancla.
    expect(ancla).toBe("Confirma si llegaron");
  });

  it("sin preguntas no aparece el grupo", async () => {
    expect((await dibujar([])).map((g) => g.titulo)).toEqual(["Por recibir", "Todas las demás"]);
    expect(ancla).toBeNull();
  });
});

describe("04 RF-COM-001.CA3 · Órdenes avisa lo que ya estaba en otra OC", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    puedo.mockResolvedValue(true);
  });

  it("muestra el aviso que dejó «Crear OC» al armar varias órdenes", async () => {
    aviso.actual = { ok: "2 productos ya estaban en otra OC (N° 12) y no se agregaron." };
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta === "/api/v1/ordenes"
        ? { ok: true, estado: 200, datos: [orden("oc-1", 13, "borrador"), orden("oc-2", 14, "borrador")] }
        : { ok: true, estado: 200, datos: { preguntas: [] } },
    );
    const doc = new DOMParser().parseFromString(renderToStaticMarkup(await Ordenes()), "text/html");
    expect(doc.querySelector(".aviso.exito")?.textContent).toBe("2 productos ya estaban en otra OC (N° 12) y no se agregaron.");
  });

  it("sin aviso no muestra nada", async () => {
    aviso.actual = {};
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta === "/api/v1/ordenes" ? { ok: true, estado: 200, datos: [orden("oc-1", 13, "borrador")] } : { ok: true, estado: 200, datos: { preguntas: [] } },
    );
    const doc = new DOMParser().parseFromString(renderToStaticMarkup(await Ordenes()), "text/html");
    expect(doc.querySelector(".aviso")).toBeNull();
  });
});
