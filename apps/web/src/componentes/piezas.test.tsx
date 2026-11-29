// @vitest-environment jsdom
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, test, vi } from "vitest";

import { AyudaWhatsApp } from "./AyudaWhatsApp";
import { EstadoVacio } from "./EstadoVacio";
import { Etiqueta } from "./Etiqueta";
import { ListaPasos, type PasoDeLista } from "./ListaPasos";

afterEach(() => vi.unstubAllEnvs());

const dibujar = (nodo: ReactNode): Document => new DOMParser().parseFromString(renderToStaticMarkup(nodo), "text/html");
/** El texto como lo oye un lector de pantalla: seguido, con los espacios duros como espacios. */
const texto = (elemento: Element | null | undefined) => (elemento?.textContent ?? "").replace(/\s+/g, " ").trim();

describe("Etiqueta · la etiqueta de góndola", () => {
  test("por defecto es ámbar y lleva su texto", () => {
    const etiqueta = dibujar(<Etiqueta>Gratis para siempre</Etiqueta>).querySelector(".etiqueta");
    expect(etiqueta?.tagName).toBe("SPAN");
    expect(etiqueta?.className).toBe("etiqueta etiqueta--ambar");
    expect(etiqueta?.textContent).toBe("Gratis para siempre");
  });

  test.each(["ambar", "petroleo", "neutra"] as const)("el tono %s tiene su clase", (tono) => {
    expect(dibujar(<Etiqueta tono={tono}>Ejemplo</Etiqueta>).querySelector(".etiqueta")?.className).toBe(`etiqueta etiqueta--${tono}`);
  });

  test("en grande suma su clase al tono y no cambia lo que se lee", () => {
    const etiqueta = dibujar(<Etiqueta tamano="grande">Gratis para siempre</Etiqueta>).querySelector(".etiqueta");
    expect(etiqueta?.className).toBe("etiqueta etiqueta--ambar etiqueta--grande");
    expect(etiqueta?.textContent).toBe("Gratis para siempre");
    expect(dibujar(<Etiqueta tamano="normal">Ejemplo</Etiqueta>).querySelector(".etiqueta")?.className).toBe("etiqueta etiqueta--ambar");
  });

  test("el agujerito es del dibujo, no del contenido: no agrega texto ni imágenes que se lean", () => {
    expect(renderToStaticMarkup(<Etiqueta>3 por aprobar</Etiqueta>)).toBe(`<span class="etiqueta etiqueta--ambar">3 por aprobar</span>`);
  });
});

describe("EstadoVacio · un vacío es una invitación a actuar", () => {
  const vacio = <EstadoVacio titulo="Todavía no subes tus ventas" mensaje="Con tus ventas Abasto calcula qué comprar." accion={{ texto: "Subir mis ventas", href: "/datos" }} />;

  test("Abastín dice qué falta: el título y el mensaje van en su globo", () => {
    const raiz = dibujar(vacio).querySelector(".estado-vacio");
    expect(raiz?.querySelector(".globo-abastin img")?.getAttribute("alt")).toBe("Abastín");
    expect(raiz?.querySelector(".globo-abastin__titulo")?.textContent).toBe("Todavía no subes tus ventas");
    expect(raiz?.querySelector(".globo-abastin__texto")?.textContent).toBe("Con tus ventas Abasto calcula qué comprar.");
  });

  test("hay un solo botón, con el siguiente paso y su destino", () => {
    const enlaces = Array.from(dibujar(vacio).querySelectorAll(".estado-vacio a"));
    expect(enlaces.map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Subir mis ventas", "/datos"]]);
    expect(enlaces[0]?.classList.contains("boton")).toBe(true);
    expect(dibujar(vacio).querySelectorAll(".estado-vacio button").length).toBe(0);
  });

  test("si la persona no puede dar el paso, no se le ofrece un botón que no sirve", () => {
    const documento = dibujar(<EstadoVacio titulo="Aún no hay proveedores" mensaje="Solo quien administra la empresa puede agregarlos." />);
    expect(documento.querySelector(".estado-vacio a")).toBeNull();
    expect(documento.querySelector(".globo-abastin__titulo")?.textContent).toBe("Aún no hay proveedores");
  });
});

describe("AyudaWhatsApp · la salida cuando alguien se queda trabado", () => {
  test("sin ABASTO_WHATSAPP_AYUDA no pinta nada", () => {
    vi.stubEnv("ABASTO_WHATSAPP_AYUDA", "");
    expect(renderToStaticMarkup(<AyudaWhatsApp />)).toBe("");
    expect(renderToStaticMarkup(<AyudaWhatsApp mensaje="Hola" texto="Escríbenos" />)).toBe("");
  });

  test("con un número que no sirve tampoco: mejor sin enlace que con uno a otra persona", () => {
    vi.stubEnv("ABASTO_WHATSAPP_AYUDA", "912345678");
    expect(renderToStaticMarkup(<AyudaWhatsApp />)).toBe("");
  });

  test("con la variable es un enlace a WhatsApp con el mensaje ya escrito", () => {
    vi.stubEnv("ABASTO_WHATSAPP_AYUDA", "56912345678");
    const enlace = dibujar(<AyudaWhatsApp />).querySelector("a.ayuda-whatsapp");
    expect(enlace?.getAttribute("href")).toBe("https://wa.me/56912345678?text=Hola%2C%20necesito%20ayuda%20con%20Abasto.");
    expect(enlace?.querySelector(".ayuda-whatsapp__texto")?.textContent).toBe("¿Necesitas ayuda? Escríbenos por WhatsApp");
  });

  test("abre en otra pestaña, lo dice, y el ícono es decorativo", () => {
    vi.stubEnv("ABASTO_WHATSAPP_AYUDA", "56912345678");
    const enlace = dibujar(<AyudaWhatsApp />).querySelector("a.ayuda-whatsapp");
    expect(enlace?.getAttribute("target")).toBe("_blank");
    expect(enlace?.getAttribute("rel")).toBe("noopener noreferrer");
    expect(enlace?.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
    expect(texto(enlace)).toBe("¿Necesitas ayuda? Escríbenos por WhatsApp (se abre en otra pestaña)");
  });

  test("cada pantalla puede poner su mensaje y su texto", () => {
    vi.stubEnv("ABASTO_WHATSAPP_AYUDA", "+56 9 1234 5678");
    const enlace = dibujar(<AyudaWhatsApp mensaje="Hola, no me llega el correo." texto="¿No te llega el correo? Escríbenos" />).querySelector("a");
    expect(enlace?.getAttribute("href")).toBe("https://wa.me/56912345678?text=Hola%2C%20no%20me%20llega%20el%20correo.");
    expect(enlace?.querySelector(".ayuda-whatsapp__texto")?.textContent).toBe("¿No te llega el correo? Escríbenos");
  });
});

describe("ListaPasos · «Deja lista tu empresa»", () => {
  const PASOS: PasoDeLista[] = [
    { titulo: "Crea tu empresa", hecho: true },
    { titulo: "Sube tus productos", detalle: "Sirve la planilla que ya usas.", hecho: true, accion: { texto: "Subir mis productos", href: "/datos/productos" } },
    { titulo: "Sube tus ventas", detalle: "Abasto las usa para calcular qué comprar.", hecho: false, accion: { texto: "Subir mis ventas", href: "/datos/ventas" } },
    { titulo: "Sube tu stock de hoy", hecho: false, accion: { texto: "Subir mi stock", href: "/datos/stock" } },
    { titulo: "Revisa los plazos de entrega", hecho: false },
  ];
  const lista = (pasos: PasoDeLista[] = PASOS, titulo?: string) => dibujar(<ListaPasos pasos={pasos} titulo={titulo} />);
  const tramosLlenos = (documento: Document) => Array.from(documento.querySelectorAll(".lista-pasos__tramo")).map((tramo) => tramo.classList.contains("lista-pasos__tramo--lleno"));

  test("dice el avance en palabras: «2 de 5 pasos hechos»", () => {
    expect(texto(lista().querySelector(".lista-pasos__avance"))).toBe("2 de 5 pasos hechos");
  });

  test("la barra tiene un tramo por paso y llena los hechos; es decorativa porque el avance ya está escrito", () => {
    const documento = lista();
    expect(documento.querySelector(".lista-pasos__barra")?.getAttribute("aria-hidden")).toBe("true");
    expect(tramosLlenos(documento)).toEqual([true, true, false, false, false]);
  });

  test.each([
    [0, [false, false, false, false, false], "0 de 5 pasos hechos"],
    [3, [true, true, true, false, false], "3 de 5 pasos hechos"],
    [5, [true, true, true, true, true], "5 de 5 pasos hechos"],
  ])("con %i pasos hechos la barra y el texto avanzan juntos", (hechos, tramos, avance) => {
    const documento = lista(PASOS.map((p, i) => ({ ...p, hecho: i < hechos })));
    expect(tramosLlenos(documento)).toEqual(tramos);
    expect(texto(documento.querySelector(".lista-pasos__avance"))).toBe(avance);
  });

  test("es una lista ordenada con su título, y la sección lleva ese nombre", () => {
    const documento = lista();
    const titulo = documento.querySelector("h2");
    expect(titulo?.textContent).toBe("Deja lista tu empresa");
    expect(documento.querySelector("section.lista-pasos")?.getAttribute("aria-labelledby")).toBe(titulo?.id);
    expect(documento.querySelectorAll("ol > li").length).toBe(5);
    expect(lista(PASOS, "Prepara tu primer pedido").querySelector("h2")?.textContent).toBe("Prepara tu primer pedido");
  });

  test("el primer paso sin hacer es el que sigue: es el único marcado como paso actual", () => {
    const pasos = Array.from(lista().querySelectorAll("ol > li"));
    expect(pasos.map((li) => li.getAttribute("aria-current"))).toEqual([null, null, "step", null, null]);
    expect(pasos.map((li) => li.className.replace("lista-pasos__paso lista-pasos__paso--", ""))).toEqual(["hecho", "hecho", "siguiente", "pendiente", "pendiente"]);
  });

  test("solo el paso que sigue lleva botón; los demás, un enlace tranquilo, y el que no tiene acción, nada", () => {
    const acciones = Array.from(lista().querySelectorAll("ol > li")).map((li) => {
      const enlace = li.querySelector("a");
      return enlace ? [enlace.textContent, enlace.getAttribute("href"), enlace.classList.contains("boton")] : null;
    });
    expect(acciones).toEqual([
      null,
      ["Subir mis productos", "/datos/productos", false],
      ["Subir mis ventas", "/datos/ventas", true],
      ["Subir mi stock", "/datos/stock", false],
      null,
    ]);
  });

  test("los pasos hechos llevan un visto y lo dicen en palabras; los demás, su número", () => {
    const pasos = Array.from(lista().querySelectorAll("ol > li"));
    expect(texto(pasos[0]?.querySelector(".lista-pasos__nombre"))).toBe("Crea tu empresa (hecho)");
    expect(pasos[0]?.querySelector(".lista-pasos__marca svg")).not.toBeNull();
    expect(pasos[0]?.querySelector(".lista-pasos__marca")?.getAttribute("aria-hidden")).toBe("true");
    expect(texto(pasos[2]?.querySelector(".lista-pasos__nombre"))).toBe("Sube tus ventas");
    expect(pasos[2]?.querySelector(".lista-pasos__marca")?.textContent).toBe("3");
    expect(pasos[4]?.querySelector(".lista-pasos__marca")?.textContent).toBe("5");
  });

  test("el detalle es opcional", () => {
    const pasos = Array.from(lista().querySelectorAll("ol > li"));
    expect(pasos[1]?.querySelector(".lista-pasos__detalle")?.textContent).toBe("Sirve la planilla que ya usas.");
    expect(pasos[0]?.querySelector(".lista-pasos__detalle")).toBeNull();
  });

  test("con todo hecho no queda ningún paso marcado como actual ni un botón que apretar", () => {
    const documento = lista(PASOS.map((p) => ({ ...p, hecho: true })));
    expect(documento.querySelector("[aria-current]")).toBeNull();
    expect(documento.querySelector("a.boton")).toBeNull();
  });

  test("si un paso posterior ya está hecho, el que sigue es el primero pendiente y el avance cuenta todos los hechos", () => {
    const documento = lista([
      { titulo: "Sube tus productos", hecho: false },
      { titulo: "Sube tus ventas", hecho: true },
      { titulo: "Sube tu stock", hecho: false },
    ]);
    expect(Array.from(documento.querySelectorAll("ol > li")).map((li) => li.getAttribute("aria-current"))).toEqual(["step", null, null]);
    expect(texto(documento.querySelector(".lista-pasos__avance"))).toBe("1 de 3 pasos hechos");
    expect(tramosLlenos(documento)).toEqual([true, false, false]);
  });

  test("sin pasos no pinta nada", () => {
    expect(renderToStaticMarkup(<ListaPasos pasos={[]} />)).toBe("");
  });
});
