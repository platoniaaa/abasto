// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Portada } from "./Portada";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let raiz: Root;
let caja: HTMLElement;

beforeEach(() => {
  location.hash = "";
  Element.prototype.scrollIntoView = vi.fn(); // jsdom no lo trae
  caja = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(caja);
  act(() => raiz.render(<Portada />));
});

afterEach(() => {
  act(() => raiz.unmount());
  caja.remove();
  vi.restoreAllMocks();
});

const uno = <T extends HTMLElement = HTMLElement>(selector: string) => {
  const el = caja.querySelector<T>(selector);
  if (!el) throw new Error(`No está ${selector}`);
  return el;
};
const boton = (nombre: string) => {
  const b = [...caja.querySelectorAll("button")].find((x) => x.textContent?.trim() === nombre || x.getAttribute("aria-label") === nombre);
  if (!b) throw new Error(`No está el botón «${nombre}»`);
  return b;
};
const apretar = (el: HTMLElement) => act(() => el.click());
const escape = () => act(() => void document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
const total = () => uno(".pt-orden__total > strong").textContent;

function mover(valor: number) {
  const barra = uno<HTMLInputElement>("#pt-cantidad");
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(barra, String(valor));
    barra.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

function elegir(i: number) {
  const lista = uno<HTMLSelectElement>("#pt-producto");
  act(() => {
    lista.value = String(i);
    lista.dispatchEvent(new Event("change", { bubbles: true }));
  });
}

test("el menú del celular se abre, y se cierra al elegir, con Escape o al tocar afuera", () => {
  const abierto = () => uno(".pt-menu").getAttribute("aria-expanded");
  apretar(boton("Abrir menú"));
  expect(abierto()).toBe("true");
  expect(document.activeElement?.textContent).toBe("Demo");
  escape();
  expect(abierto()).toBe("false");
  expect(document.activeElement).toBe(uno(".pt-menu"));
  apretar(boton("Abrir menú"));
  apretar(uno('nav a[href="#preguntas"]'));
  expect(abierto()).toBe("false");
  apretar(boton("Abrir menú"));
  apretar(uno(".pt-marca"));
  expect(abierto()).toBe("false");
  apretar(boton("Abrir menú"));
  apretar(uno("#pt-titulo"));
  expect(abierto()).toBe("false");
});

test("cada pregunta muestra su respuesta", () => {
  expect(uno("#pt-respuesta").textContent).toContain("te propongo pedir 52");
  apretar(boton("¿Y si pido menos?"));
  expect(uno("#pt-respuesta").textContent).toContain("$106.800 menos");
  expect(boton("¿Y si pido menos?").getAttribute("aria-pressed")).toBe("true");
  expect(boton("¿Por qué 52?").getAttribute("aria-pressed")).toBe("false");
});

test("al bajar el látex a 40 el total baja, y se puede volver a lo sugerido", () => {
  expect(total()).toBe("$650.250");
  mover(40);
  expect(total()).toBe("$543.450");
  expect(uno(".pt-ajuste__nivel").textContent).toBe("40 galones");
  expect(uno("#pt-cantidad").style.getPropertyValue("--avance")).toMatch(/^38\.46/);
  mover(1);
  expect(uno(".pt-ajuste__nivel").textContent).toBe("1 galón");
  apretar(boton("Volver a las cantidades sugeridas"));
  expect(total()).toBe("$650.250");
  expect(caja.querySelector(".pt-ajuste__volver")).toBeNull();
});

test("con todo en cero no se puede aprobar", () => {
  for (const i of [0, 1, 2, 3]) {
    elegir(i);
    mover(0);
  }
  expect(total()).toBe("$0");
  expect(boton("Aprobar pedido de ejemplo").disabled).toBe(true);
  expect(uno(".pt-orden").textContent).toContain("Agrega al menos un producto para aprobar.");
});

test("al aprobar dice que es un ejemplo sin envío, y se puede volver a probar", () => {
  mover(40);
  apretar(boton("Aprobar pedido de ejemplo"));
  expect(uno(".pt-orden__aviso").textContent).toBe("Aprobaste el ejemplo. No se envió al proveedor.");
  expect(uno(".pt-orden__marca").textContent).toBe("Aprobada");
  expect(caja.querySelector(".pt-ajuste")).toBeNull();
  apretar(boton("Volver a probar"));
  expect(total()).toBe("$650.250");
  expect(uno(".pt-orden__marca").textContent).toBe("Ejemplo");
});

test("«+» abre el detalle de un plan a la vez, sin esconder los botones", () => {
  const abiertos = () => [...caja.querySelectorAll(".pt-plan--abierto h3")].map((h) => h.textContent);
  apretar(boton("Qué incluye Premium"));
  expect(abiertos()).toEqual(["Premium"]);
  apretar(boton("Qué incluye Gratis"));
  expect(abiertos()).toEqual(["Gratis"]);
  apretar(boton("Qué incluye Gratis"));
  expect(abiertos()).toEqual([]);
  expect(caja.querySelectorAll(".pt-plan__boton")).toHaveLength(3);
});

test("llegar a #modelo abre esa pregunta", () => {
  const modelo = uno<HTMLDetailsElement>("#modelo");
  expect(modelo.open).toBe(false);
  act(() => {
    location.hash = "#modelo";
    window.dispatchEvent(new Event("hashchange"));
  });
  expect(modelo.open).toBe(true);
});

test("el video parte al pedirlo, se amplía bloqueando lo de atrás y Escape lo devuelve", () => {
  const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
  apretar(boton("Ver demo de Abasto, 46 segundos"));
  expect(play).toHaveBeenCalledOnce();
  expect(caja.querySelector(".pt-tapa")).toBeNull();
  act(() => void uno("video").dispatchEvent(new Event("playing")));
  apretar(boton("Ampliar video"));
  expect(uno("#demo").className).toContain("pt-demo--ampliada");
  expect(uno("#planes").inert).toBe(true);
  expect(uno(".pt-barra").inert).toBe(true);
  escape();
  expect(uno("#demo").className).not.toContain("pt-demo--ampliada");
  expect(uno("#planes").inert).toBe(false);
  expect(document.documentElement.className).not.toContain("pt-viendo");
});

test("si falla solo el primer formato, no se avisa: el navegador sigue con el otro", () => {
  vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
  apretar(boton("Ver demo de Abasto, 46 segundos"));
  act(() => void uno('source[type="video/webm"]').dispatchEvent(new Event("error")));
  expect(caja.querySelector(".pt-demo__error[role=status]")).toBeNull();
  act(() => void uno('source[type="video/mp4"]').dispatchEvent(new Event("error")));
  expect(uno(".pt-demo__error[role=status]").textContent).toContain("no se pudo reproducir");
});

test("si el video falla, se ofrece descargarlo", () => {
  vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
  apretar(boton("Ver demo de Abasto, 46 segundos"));
  act(() => void uno("video").dispatchEvent(new Event("error")));
  expect(uno(".pt-demo__error").textContent).toContain("El video no se pudo reproducir.");
  expect(uno(".pt-demo__error a").getAttribute("href")).toBe("/portada/recorrido.mp4");
});
