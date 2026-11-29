// @vitest-environment jsdom
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, test } from "vitest";

import { Abastin } from "./Abastin";
import { CargandoAbastin } from "./CargandoAbastin";
import { GloboAbastin } from "./GloboAbastin";

const dibujar = (nodo: ReactNode): Document => new DOMParser().parseFromString(renderToStaticMarkup(nodo), "text/html");

describe("Abastin · el avatar", () => {
  test("es el símbolo de la marca en una imagen con su tamaño fijado y su nombre como texto alternativo", () => {
    const imagen = dibujar(<Abastin />).querySelector("img");
    expect(imagen?.getAttribute("src")).toBe("/marca/abasto-logo-simbolo-transparente.png");
    expect(imagen?.getAttribute("alt")).toBe("Abastín");
    expect([imagen?.getAttribute("width"), imagen?.getAttribute("height")]).toEqual(["48", "48"]);
    expect(imagen?.parentElement?.className).toBe("abastin abastin--m");
  });

  test.each([
    ["s", "32"],
    ["m", "48"],
    ["l", "72"],
  ] as const)("el tamaño %s reserva %s px de lado antes de que la imagen cargue", (tamano, lado) => {
    const documento = dibujar(<Abastin tamano={tamano} />);
    const imagen = documento.querySelector("img");
    expect([imagen?.getAttribute("width"), imagen?.getAttribute("height")]).toEqual([lado, lado]);
    expect(documento.querySelector(".abastin")?.classList.contains(`abastin--${tamano}`)).toBe(true);
  });

  test("con el texto alternativo vacío la imagen es decorativa", () => {
    const imagen = dibujar(<Abastin alt="" />).querySelector("img");
    expect(imagen?.hasAttribute("alt")).toBe(true);
    expect(imagen?.getAttribute("alt")).toBe("");
  });

  test("no usa estilos en línea ni next/image: la política de seguridad solo admite estilos de archivo", () => {
    const html = renderToStaticMarkup(<Abastin tamano="l" />);
    expect(html).not.toContain("style=");
    expect(html).not.toContain("_next/image");
  });
});

describe("GloboAbastin · Abastín habla", () => {
  test("muestra el avatar y, en el globo, el título y lo que dice", () => {
    const documento = dibujar(<GloboAbastin titulo="Esta semana compra $1.240.000">Son 3 proveedores.</GloboAbastin>);
    const raiz = documento.querySelector(".globo-abastin");
    expect(raiz?.querySelector("img")?.getAttribute("alt")).toBe("Abastín");
    expect(raiz?.querySelector(".globo-abastin__globo .globo-abastin__titulo")?.textContent).toBe("Esta semana compra $1.240.000");
    expect(raiz?.querySelector(".globo-abastin__globo .globo-abastin__texto")?.textContent).toBe("Son 3 proveedores.");
  });

  test("quien escucha la pantalla oye primero quién habla y después lo que dice", () => {
    const raiz = dibujar(<GloboAbastin titulo="Hola">Te muestro qué comprar.</GloboAbastin>).querySelector(".globo-abastin");
    const [primero, segundo] = Array.from(raiz?.children ?? []);
    expect(primero?.querySelector("img")?.getAttribute("alt")).toBe("Abastín");
    expect(segundo?.className).toBe("globo-abastin__globo");
  });

  test("sin título solo va el texto", () => {
    const documento = dibujar(<GloboAbastin>Sube tus ventas y te muestro qué comprar esta semana.</GloboAbastin>);
    expect(documento.querySelector(".globo-abastin__titulo")).toBeNull();
    expect(documento.querySelector(".globo-abastin__texto")?.textContent).toBe("Sube tus ventas y te muestro qué comprar esta semana.");
  });

  test("admite varios párrafos", () => {
    const documento = dibujar(
      <GloboAbastin titulo="Tu planilla trae 14 productos que no conozco">
        <p>Revísalos.</p>
        <p>Si son nuevos, agrégalos.</p>
      </GloboAbastin>,
    );
    expect(Array.from(documento.querySelectorAll(".globo-abastin__texto p")).map((p) => p.textContent)).toEqual(["Revísalos.", "Si son nuevos, agrégalos."]);
  });
});

describe("CargandoAbastin · la carga", () => {
  test("se anuncia como estado, con lo que Abastín está haciendo", () => {
    const estado = dibujar(<CargandoAbastin texto="Calculando tus compras" />).querySelector('[role="status"]');
    expect(estado?.className).toBe("cargando-abastin");
    expect(estado?.textContent).toBe("Calculando tus compras");
  });

  test("el avatar y los puntos son decorativos: el lector de pantalla solo oye el texto", () => {
    const estado = dibujar(<CargandoAbastin texto="Armando tu pedido" />).querySelector('[role="status"]');
    expect(estado?.querySelector("img")?.getAttribute("alt")).toBe("");
    const puntos = estado?.querySelector(".cargando-abastin__puntos");
    expect(puntos?.getAttribute("aria-hidden")).toBe("true");
    expect(puntos?.children.length).toBe(3);
    expect(puntos?.textContent).toBe("");
  });

  test.each([
    ["Leyendo tu planilla\u2026", "Leyendo tu planilla"],
    ["Calculando...", "Calculando"],
    ["  Creando tu empresa \u2026 ", "Creando tu empresa"],
  ])("los puntos suspensivos que traiga el texto sobran: «%s» se muestra como «%s»", (texto, esperado) => {
    expect(dibujar(<CargandoAbastin texto={texto} />).querySelector('[role="status"]')?.textContent).toBe(esperado);
  });

  test("los puntos viajan pegados a la última palabra, para no quedar solos en una línea", () => {
    const fin = dibujar(<CargandoAbastin texto="Leyendo tu planilla de ventas" />).querySelector(".cargando-abastin__fin");
    expect(fin?.textContent).toBe("ventas");
    expect(fin?.querySelector(".cargando-abastin__puntos")).not.toBeNull();
    const unaPalabra = dibujar(<CargandoAbastin texto="Calculando" />).querySelector(".cargando-abastin__fin");
    expect(unaPalabra?.textContent).toBe("Calculando");
  });
});
