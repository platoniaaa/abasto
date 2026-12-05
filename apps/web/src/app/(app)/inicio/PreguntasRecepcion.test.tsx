// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { PreguntaRecepcion } from "../../../lib/recepcion";

const llamarApi = vi.fn();
const puedo = vi.fn(async () => true);
vi.mock("../../../lib/api", () => ({ llamarApi: (ruta: string) => llamarApi(ruta) }));
vi.mock("../../../lib/rol", () => ({ puedo: () => puedo() }));
vi.mock("./acciones", () => ({ responderRecepcion: vi.fn() }));

import { PreguntasRecepcion } from "./PreguntasRecepcion";

function pregunta(numero: number, cambios: Partial<PreguntaRecepcion> = {}): PreguntaRecepcion {
  return {
    orden_id: `oc-${numero}`, numero, revision: 2, proveedor: "Proveedor Uno", sucursal_id: "s1", sucursal: "Casa matriz",
    tipo: "pregunta", texto: `¿Llegó el pedido N.º ${numero} de Proveedor Uno a Casa matriz?`, fecha_esperada: "2026-12-04",
    dias_sin_confirmar: 0, alerta_fija: false, lineas: [], ...cambios,
  };
}

async function dibujar(preguntas: PreguntaRecepcion[], ok = true) {
  llamarApi.mockResolvedValue(ok ? { ok: true, estado: 200, datos: { preguntas } } : { ok: false, estado: 500, error: { mensaje: "x" } });
  const nodo = await PreguntasRecepcion();
  const html = nodo ? renderToStaticMarkup(nodo) : "";
  return { html, doc: new DOMParser().parseFromString(html, "text/html") };
}

describe("04 RF-COM-035 · «¿Llegaron tus pedidos?» en Inicio", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    puedo.mockResolvedValue(true);
  });

  it("sin preguntas, sin permiso o si la API falla, no dibuja nada", async () => {
    expect((await dibujar([])).html).toBe("");
    expect((await dibujar([pregunta(1)], false)).html).toBe("");
    puedo.mockResolvedValue(false);
    expect((await dibujar([pregunta(1)])).html).toBe("");
  });

  it("muestra el texto exacto y los tres botones", async () => {
    const { doc } = await dibujar([pregunta(12)]);
    expect(doc.querySelector("#t-recepcion")?.textContent).toBe("¿Llegaron tus pedidos?");
    expect(doc.body.textContent).toContain("Confirma lo que llegó para que tu stock en camino quede al día.");
    expect(doc.body.textContent).toContain("¿Llegó el pedido N.º 12 de Proveedor Uno a Casa matriz?");
    expect([...doc.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Llegó completo", "No ha llegado"]);
    const parcial = doc.querySelector("a.btn");
    expect(parcial?.textContent).toBe("Llegó parcial");
    expect(parcial?.getAttribute("href")).toBe("/ordenes/oc-12#pregunta-recepcion");
    expect(doc.body.innerHTML).not.toContain("style=");
  });

  it("cada pedido tiene sus botones en un grupo con nombre y «Llegó completo» pide el día en que llegó", async () => {
    const { doc } = await dibujar([pregunta(12), pregunta(13)]);
    const grupos = [...doc.querySelectorAll('[role="group"]')];
    expect(grupos.map((g) => g.getAttribute("aria-label"))).toEqual([
      "Responder: ¿Llegó el pedido N.º 12 de Proveedor Uno a Casa matriz?",
      "Responder: ¿Llegó el pedido N.º 13 de Proveedor Uno a Casa matriz?",
    ]);
    const fecha = doc.querySelector<HTMLInputElement>("#llego_oc-12");
    expect(fecha?.getAttribute("name")).toBe("llego_el");
    expect(fecha?.getAttribute("type")).toBe("date");
    expect(doc.querySelector('label[for="llego_oc-12"]')?.textContent).toBe("Llegó el");
  });

  it("los botones que se repiten dicen de qué pedido son (número de OC y proveedor)", async () => {
    const { doc } = await dibujar([pregunta(12), pregunta(13, { proveedor: "Proveedor Dos" })]);
    const nombres = [...doc.querySelectorAll("button, a.btn, input[type=date]")].map((b) => b.getAttribute("aria-label"));
    expect(nombres).toEqual([
      "Llegó el: pedido N.º 12 de Proveedor Uno",
      "Llegó completo: pedido N.º 12 de Proveedor Uno",
      "Llegó parcial: pedido N.º 12 de Proveedor Uno",
      "No ha llegado: pedido N.º 12 de Proveedor Uno",
      "Llegó el: pedido N.º 13 de Proveedor Dos",
      "Llegó completo: pedido N.º 13 de Proveedor Dos",
      "Llegó parcial: pedido N.º 13 de Proveedor Dos",
      "No ha llegado: pedido N.º 13 de Proveedor Dos",
    ]);
  });

  it("con 5 avisos sin respuesta queda la alerta fija, y muestra hasta 5 preguntas", async () => {
    const lista = [pregunta(1, { alerta_fija: true, dias_sin_confirmar: 8 }), ...[2, 3, 4, 5, 6, 7].map((n) => pregunta(n))];
    const { doc } = await dibujar(lista);
    expect(doc.querySelector(".chip")?.textContent).toBe("Pedido sin confirmar hace 8 días");
    expect(doc.querySelectorAll("li.fila-dato")).toHaveLength(5);
    expect(doc.body.textContent).toContain("Hay 2 pedidos más por confirmar: los ves en Órdenes, en «Confirma si llegaron».");
    const enlace = [...doc.querySelectorAll("a")].find((a) => a.textContent === "Órdenes");
    expect(enlace?.getAttribute("href")).toBe("/ordenes#por-confirmar");
  });

  it("una recepción inferida se confirma con «Sí, llegó»", async () => {
    const { doc } = await dibujar([pregunta(9, { tipo: "confirmar_inferida", texto: "¿Confirmas que llegó el pedido N.º 9 de Proveedor Uno a Casa matriz?" })]);
    expect(doc.querySelector("button")?.textContent).toBe("Sí, llegó");
  });
});
