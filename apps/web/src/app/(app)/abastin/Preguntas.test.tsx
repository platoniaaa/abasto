// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import {
  BOTON_AHORA_NO,
  BOTON_AJUSTAR,
  BOTON_DALE,
  BOTON_DALE_COMPRADOR,
  BOTON_DALE_SIN_ENVIO,
  MOTIVOS,
  type Pregunta,
  encabezadoPreguntas,
} from "./companero";
import { FormAhoraNo, ListaPreguntas } from "./Preguntas";

vi.mock("next/link", () => ({ default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a> }));

function pregunta(p: Partial<Pregunta> = {}): Pregunta {
  return {
    pregunta_id: "p1",
    orden_id: "o1",
    revision: 4,
    numero: 12,
    proveedor: "Ferretería Sur",
    monto_clp: 480000,
    productos: 3,
    texto: "¿Envío la orden a Ferretería Sur por $480.000 (3 productos)?",
    dias_esperando: 0,
    puede_aprobar: true,
    ...p,
  };
}

const accion = () => () => undefined;

function dom(html: string): HTMLElement {
  return new DOMParser().parseFromString(html, "text/html").body;
}

describe("05 RF-ABA-152 · Abasto pregunta por cada orden", () => {
  it("muestra la pregunta con sus tres respuestas", () => {
    const d = dom(renderToStaticMarkup(<ListaPreguntas preguntas={[pregunta()]} esperas={[]} accion={accion} />));
    expect(d.textContent).toContain("¿Envío la orden a Ferretería Sur por $480.000 (3 productos)?");
    expect(d.textContent).toContain(encabezadoPreguntas(1));
    const botones = [...d.querySelectorAll("button, summary")].map((b) => b.textContent);
    expect(botones).toEqual([BOTON_DALE, BOTON_AJUSTAR, BOTON_AHORA_NO, "Listo"]);
    expect(d.textContent).toContain("Nada sale al proveedor sin tu «dale».");
  });

  it("al Comprador le dice que su «dale» pide el visto bueno", () => {
    const d = dom(renderToStaticMarkup(<ListaPreguntas preguntas={[pregunta({ puede_aprobar: false })]} esperas={[]} accion={accion} />));
    expect(d.querySelector("button")?.textContent).toBe(BOTON_DALE_COMPRADOR);
  });

  it("si «dale» no la envía (Gratis o portal), el botón dice que la aprueba", () => {
    const d = dom(renderToStaticMarkup(<ListaPreguntas preguntas={[pregunta({ envia: false })]} esperas={[]} accion={accion} />));
    expect(d.querySelector("button")?.textContent).toBe(BOTON_DALE_SIN_ENVIO);
  });

  it("con varias preguntas, cada botón dice de qué orden es para el lector de pantalla", () => {
    const otra = pregunta({ pregunta_id: "p2", orden_id: "o2", texto: "¿Envío la orden a Repuestos Ñuble por $90.000 (1 producto)?" });
    const d = dom(renderToStaticMarkup(<ListaPreguntas preguntas={[pregunta(), otra]} esperas={[]} accion={accion} />));
    const controles = [...d.querySelectorAll("button, summary")];
    expect(controles.length).toBe(8);
    for (const c of controles) {
      const id = c.getAttribute("aria-describedby");
      expect(id).toBeTruthy();
      expect(d.querySelector(`#${id}`)?.textContent).toMatch(/^¿Envío la orden a /);
    }
    expect(d.querySelector("#pregunta-p2")?.textContent).toContain("Repuestos Ñuble");
  });

  it("«Ahora no» pide un motivo corto opcional", () => {
    const d = dom(renderToStaticMarkup(<FormAhoraNo id="x" accion={() => undefined} />));
    const radios = [...d.querySelectorAll<HTMLInputElement>('input[type="radio"][name="motivo"]')];
    expect(radios.map((r) => r.value)).toEqual(MOTIVOS.map((m) => m.valor));
    expect(radios.some((r) => r.required)).toBe(false);
    expect(d.textContent).toContain("No hay plata por ahora");
    expect(d.textContent).toContain("¿Algo más? (opcional)");
    expect(d.querySelector<HTMLInputElement>('input[name="texto"]')?.maxLength).toBe(140);
  });

  it("muestra las esperas y nada si no hay preguntas", () => {
    const espera = "La orden a Ferretería Sur espera tu respuesta hace 2 días.";
    const d = dom(renderToStaticMarkup(<ListaPreguntas preguntas={[]} esperas={[espera]} accion={accion} />));
    expect(d.textContent).toContain(espera);
    expect(renderToStaticMarkup(<ListaPreguntas preguntas={[]} esperas={[]} accion={accion} />)).toBe("");
  });

  it("el encabezado cuenta las órdenes", () => {
    expect(encabezadoPreguntas(1)).toBe("Tengo una orden lista para tu respuesta:");
    expect(encabezadoPreguntas(3)).toBe("Tengo 3 órdenes listas para tu respuesta:");
  });
});
