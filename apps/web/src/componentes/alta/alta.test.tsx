// @vitest-environment jsdom
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, test } from "vitest";

import { MarcoAlta } from "./MarcoAlta";
import { PanelBeneficios } from "./PanelBeneficios";
import { type PasoAlta, PasosAlta } from "./PasosAlta";
import { type RubroEjemplo, TarjetaEjemplo } from "./TarjetaEjemplo";
import { COMPRA_EJEMPLO, PEDIR } from "../portada/VentanaEjemplo";

const dibujar = (nodo: ReactNode): Document => new DOMParser().parseFromString(renderToStaticMarkup(nodo), "text/html");
/** El texto como lo oye un lector de pantalla: seguido, con los espacios duros como espacios. */
const texto = (elemento: Element | null | undefined) => (elemento?.textContent ?? "").replace(/\s+/g, " ").trim();

describe("PasosAlta · dónde va la persona en el alta", () => {
  const pasos = (actual: PasoAlta) => Array.from(dibujar(<PasosAlta actual={actual} />).querySelectorAll("ol.pasos-alta > li"));

  test("es una lista ordenada con nombre y sus tres pasos: Cuenta, Tu negocio, Listo", () => {
    const lista = dibujar(<PasosAlta actual={1} />).querySelector("ol.pasos-alta");
    expect(lista?.getAttribute("aria-label")).toBe("Pasos para empezar");
    expect(Array.from(lista?.querySelectorAll(".pasos-alta__rotulo") ?? []).map((r) => r.firstChild?.textContent)).toEqual(["Cuenta", "Tu negocio", "Listo"]);
  });

  test.each([
    [1, ["step", null, null], ["actual", "pendiente", "pendiente"]],
    [2, [null, "step", null], ["hecho", "actual", "pendiente"]],
    [3, [null, null, "step"], ["hecho", "hecho", "actual"]],
  ] as const)("en el paso %i solo ese paso es el actual", (actual, corrientes, estados) => {
    const lista = pasos(actual);
    expect(lista.map((li) => li.getAttribute("aria-current"))).toEqual(corrientes);
    expect(lista.map((li) => li.className.replace("pasos-alta__paso pasos-alta__paso--", ""))).toEqual(estados);
  });

  test("los pasos hechos llevan un visto y lo dicen en palabras; los demás muestran su número", () => {
    const [cuenta, negocio, listo] = pasos(2);
    expect(cuenta?.querySelector(".pasos-alta__marca svg")).not.toBeNull();
    expect(texto(cuenta?.querySelector(".pasos-alta__rotulo"))).toBe("Cuenta (hecho)");
    expect(negocio?.querySelector(".pasos-alta__marca")?.textContent).toBe("2");
    expect(texto(negocio?.querySelector(".pasos-alta__rotulo"))).toBe("Tu negocio");
    expect(listo?.querySelector(".pasos-alta__marca")?.textContent).toBe("3");
    expect(listo?.querySelector("svg")).toBeNull();
  });

  test("las marcas son decorativas: el orden lo da la lista y el estado va en palabras", () => {
    for (const marca of Array.from(dibujar(<PasosAlta actual={3} />).querySelectorAll(".pasos-alta__marca"))) expect(marca.getAttribute("aria-hidden")).toBe("true");
  });
});

describe("TarjetaEjemplo · la sugerencia de compra de ejemplo", () => {
  const productos = (documento: Document) => Array.from(documento.querySelectorAll(".tarjeta-ejemplo__nombre")).map((p) => texto(p));

  test("dice «Esta semana compra $1.240.000 a 3 proveedores» y lleva la etiqueta «Ejemplo»", () => {
    const tarjeta = dibujar(<TarjetaEjemplo />).querySelector(".tarjeta-ejemplo");
    expect(texto(tarjeta?.querySelector(".tarjeta-ejemplo__resumen"))).toBe("Esta semana compra $1.240.000 a 3 proveedores");
    expect(tarjeta?.querySelector(".etiqueta.etiqueta--ambar")?.textContent).toBe("Ejemplo");
    expect(tarjeta?.querySelectorAll(".etiqueta").length).toBe(1);
  });

  test("por defecto el ejemplo es de ferretería y cuenta la misma historia que la portada", () => {
    expect(productos(dibujar(<TarjetaEjemplo />))).toEqual(PEDIR.slice(0, 3).map((p) => p.producto));
    expect(productos(dibujar(<TarjetaEjemplo />))).toEqual(["Cemento 25 kg", "Pintura látex 1 galón", "Tornillo 6 mm"]);
    const primera = dibujar(<TarjetaEjemplo />).querySelector(".tarjeta-ejemplo__fila");
    expect(texto(primera?.querySelector(".tarjeta-ejemplo__estado"))).toBe("Riesgo de quiebre: Te quedan 8 días");
    expect(texto(primera?.querySelector(".tarjeta-ejemplo__cantidad"))).toBe("Comprar 40 sacos");
    const resumen = texto(dibujar(<TarjetaEjemplo />).querySelector(".tarjeta-ejemplo__resumen"));
    expect(resumen).toBe(`Esta semana compra ${COMPRA_EJEMPLO.monto} a ${COMPRA_EJEMPLO.proveedores} proveedores`);
    expect(productos(dibujar(<TarjetaEjemplo rubro="ferreteria" />))).toEqual(productos(dibujar(<TarjetaEjemplo />)));
  });

  test("para repuestos: filtros de aceite, pastillas de freno y baterías", () => {
    expect(productos(dibujar(<TarjetaEjemplo rubro="repuestos" />))).toEqual(["Filtro de aceite", "Pastillas de freno", "Batería 12 V"]);
  });

  test("un rubro que la tarjeta no conoce muestra el de ferretería en vez de quedar vacía", () => {
    expect(productos(dibujar(<TarjetaEjemplo rubro={"distribuidora" as RubroEjemplo} />))).toEqual(productos(dibujar(<TarjetaEjemplo />)));
  });

  test.each(["ferreteria", "repuestos"] as const)("en %s cada fila trae su semáforo dicho en palabras, cuánto alcanza y cuánto comprar", (rubro) => {
    const filas = Array.from(dibujar(<TarjetaEjemplo rubro={rubro} />).querySelectorAll(".tarjeta-ejemplo__fila"));
    expect(filas.length).toBe(3);
    for (const fila of filas) {
      expect(fila.querySelector("svg.tarjeta-ejemplo__luz")?.getAttribute("aria-hidden")).toBe("true");
      expect(texto(fila.querySelector(".tarjeta-ejemplo__estado"))).toMatch(/^Riesgo de quiebre: Te quedan \d+ días$/);
      expect(texto(fila.querySelector(".tarjeta-ejemplo__cantidad"))).toMatch(/^Comprar \d+ (sacos|galones|cajas|unidades|juegos)$/);
    }
  });

  test("cada fila se lee en orden: el producto, cómo está su stock y cuánto comprar", () => {
    const filas = Array.from(dibujar(<TarjetaEjemplo rubro="repuestos" />).querySelectorAll(".tarjeta-ejemplo__fila"));
    for (const fila of filas) {
      expect(Array.from(fila.children).map((hijo) => (hijo.getAttribute("class") ?? "").split(" ")[0])).toEqual([
        "tarjeta-ejemplo__luz",
        "tarjeta-ejemplo__nombre",
        "tarjeta-ejemplo__estado",
        "tarjeta-ejemplo__cantidad",
      ]);
    }
    expect(Array.from(filas[0]?.querySelectorAll("p") ?? []).map((parrafo) => texto(parrafo))).toEqual(["Filtro de aceite", "Riesgo de quiebre: Te quedan 5 días", "Comprar 100 unidades"]);
  });

  test("el semáforo usa las formas de la app: lo primero que pedir es lo que se acaba antes, en rojo", () => {
    const luces = Array.from(dibujar(<TarjetaEjemplo />).querySelectorAll(".tarjeta-ejemplo__fila")).map((fila) => [
      fila.querySelector("svg")?.classList.contains("tarjeta-ejemplo__luz--rojo") ? "rojo" : "verde",
      texto(fila.querySelector(".tarjeta-ejemplo__estado")).split(":")[0],
    ]);
    expect(luces).toEqual([
      ["rojo", "Riesgo de quiebre"],
      ["rojo", "Riesgo de quiebre"],
      ["rojo", "Riesgo de quiebre"],
    ]);
  });

  test("es una figura con nombre que dice que es un ejemplo", () => {
    expect(dibujar(<TarjetaEjemplo />).querySelector("figure.tarjeta-ejemplo")?.getAttribute("aria-label")).toBe("Ejemplo de lo que Abasto te sugiere comprar");
  });

  test("no usa estilos en línea: el movimiento de las filas va en su hoja de estilos", () => {
    expect(renderToStaticMarkup(<TarjetaEjemplo />)).not.toContain("style=");
  });
});

describe("PanelBeneficios · el contenido por defecto del panel", () => {
  test("Abastín saluda, muestra la tarjeta de ejemplo y deja los tres beneficios", () => {
    const panel = dibujar(<PanelBeneficios />).querySelector(".panel-beneficios");
    expect(panel?.querySelector(".globo-abastin__titulo")?.textContent).toBe("Hola, soy Abastín");
    expect(panel?.querySelector(".globo-abastin__texto")?.textContent).toBe("Tu comprador digital: te digo qué comprar, cuánto y cuándo.");
    expect(panel?.querySelector(".tarjeta-ejemplo")).not.toBeNull();
    expect(Array.from(panel?.querySelectorAll(".panel-beneficios__beneficio") ?? []).map((li) => li.textContent)).toEqual([
      "Ves qué comprar esta semana",
      "Gratis para siempre, sin tarjeta",
      "Tus datos son solo de tu empresa",
    ]);
  });

  test("cada beneficio lleva su ícono, decorativo", () => {
    const iconos = Array.from(dibujar(<PanelBeneficios />).querySelectorAll(".panel-beneficios__beneficio svg"));
    expect(iconos.length).toBe(3);
    for (const icono of iconos) expect(icono.getAttribute("aria-hidden")).toBe("true");
  });

  test("los beneficios son una lista", () => {
    expect(dibujar(<PanelBeneficios />).querySelectorAll("ul.panel-beneficios__lista > li").length).toBe(3);
  });

  test("el ejemplo sigue al rubro y la frase de Abastín se puede cambiar", () => {
    const panel = dibujar(<PanelBeneficios rubro="repuestos" saludo="Dime a qué te dedicas y te muestro un ejemplo de tu rubro." />);
    expect(texto(panel.querySelector(".tarjeta-ejemplo__nombre"))).toBe("Filtro de aceite");
    expect(panel.querySelector(".globo-abastin__texto")?.textContent).toBe("Dime a qué te dedicas y te muestro un ejemplo de tu rubro.");
  });

  test("la tarjeta y los beneficios van marcados como extra: en celular el panel deja solo a Abastín y su frase", () => {
    const panel = dibujar(<PanelBeneficios />).querySelector(".panel-beneficios");
    const extras = Array.from(panel?.querySelectorAll(".marco-alta__extra") ?? []);
    expect(extras.length).toBe(2);
    expect(extras[0]?.querySelector(".tarjeta-ejemplo")).not.toBeNull();
    expect(extras[1]?.classList.contains("panel-beneficios__lista")).toBe(true);
    expect(panel?.querySelector(".globo-abastin")?.closest(".marco-alta__extra")).toBeNull();
  });
});

describe("MarcoAlta · el marco de las pantallas del alta", () => {
  const marco = (
    <MarcoAlta paso={2}>
      <h1>Cuéntanos de tu negocio</h1>
      <p>Formulario</p>
    </MarcoAlta>
  );

  test("la clase de la raíz es exactamente «marco-alta»", () => {
    const raiz = dibujar(marco).body.firstElementChild;
    expect(raiz?.className).toBe("marco-alta");
  });

  test("el contenido lleva primero los pasos y después lo que le pasen", () => {
    const contenido = dibujar(marco).querySelector(".marco-alta > .marco-alta__contenido");
    const hijos = Array.from(contenido?.children ?? []);
    expect(hijos.map((h) => h.tagName)).toEqual(["OL", "H1", "P"]);
    expect(hijos[0]?.classList.contains("pasos-alta")).toBe(true);
    expect(hijos[1]?.textContent).toBe("Cuéntanos de tu negocio");
  });

  test("los pasos marcan el paso que se le pide", () => {
    const actual = dibujar(marco).querySelector('.pasos-alta [aria-current="step"]');
    expect(texto(actual?.querySelector(".pasos-alta__rotulo"))).toBe("Tu negocio");
  });

  test("sin decir nada, el panel trae los beneficios", () => {
    const panel = dibujar(marco).querySelector(".marco-alta > aside.marco-alta__panel");
    expect(panel?.querySelector(".panel-beneficios")).not.toBeNull();
    expect(panel?.getAttribute("aria-label")).toBe("Abastín, tu comprador digital");
  });

  test("en el orden de lectura el contenido va antes que el panel: el formulario es lo primero", () => {
    const raiz = dibujar(marco).querySelector(".marco-alta");
    expect(Array.from(raiz?.children ?? []).map((h) => h.className)).toEqual(["marco-alta__contenido", "marco-alta__panel"]);
  });

  test("un panel propio reemplaza al de beneficios", () => {
    const documento = dibujar(
      <MarcoAlta paso={3} panel={<p>Ya casi</p>}>
        <p>Listo</p>
      </MarcoAlta>,
    );
    expect(documento.querySelector(".marco-alta__panel")?.textContent).toBe("Ya casi");
    expect(documento.querySelector(".panel-beneficios")).toBeNull();
  });

  test("con el panel en null el marco queda sin panel", () => {
    const documento = dibujar(
      <MarcoAlta paso={1} panel={null}>
        <p>Formulario</p>
      </MarcoAlta>,
    );
    expect(documento.querySelector(".marco-alta__panel")).toBeNull();
    expect(documento.querySelector(".marco-alta")?.getAttribute("data-panel")).toBe("no");
    expect(documento.querySelector(".marco-alta__contenido .pasos-alta")).not.toBeNull();
  });
});
