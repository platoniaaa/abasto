// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, test, vi } from "vitest";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));

import Pagina from "./page";

afterEach(() => vi.unstubAllEnvs());

type Busqueda = { vista?: string; paso?: string; panel?: string };
const pagina = (busqueda: Busqueda = {}) => Pagina({ searchParams: Promise.resolve(busqueda) });
const dibujar = async (busqueda: Busqueda = {}): Promise<Document> => new DOMParser().parseFromString(renderToStaticMarkup(await pagina(busqueda)), "text/html");

describe("/dev/piezas · la muestra de las piezas", () => {
  test("no existe fuera del ambiente local", async () => {
    for (const ambiente of ["ci", "pruebas", "produccion", ""]) {
      vi.stubEnv("ABASTO_AMBIENTE", ambiente);
      await expect(pagina()).rejects.toThrow("NEXT_NOT_FOUND");
      await expect(pagina({ vista: "alta", paso: "2" })).rejects.toThrow("NEXT_NOT_FOUND");
    }
  });

  test("en local muestra todas las piezas", async () => {
    vi.stubEnv("ABASTO_AMBIENTE", "local");
    vi.stubEnv("ABASTO_WHATSAPP_AYUDA", "56900000000");
    const documento = await dibujar();
    for (const raiz of [
      ".etiqueta",
      ".abastin",
      ".globo-abastin",
      ".cargando-abastin",
      ".estado-vacio",
      ".ayuda-whatsapp",
      ".lista-pasos",
      ".pasos-alta",
      ".tarjeta-ejemplo",
      ".panel-beneficios",
      ".marco-alta",
    ]) {
      expect(documento.querySelector(raiz), raiz).not.toBeNull();
    }
    expect(documento.querySelector("h1")?.textContent).toBe("Piezas del rediseño");
  });

  test("muestra las variantes: los tres tonos de etiqueta, los tres tamaños del avatar, los dos rubros y los tres pasos", async () => {
    vi.stubEnv("ABASTO_AMBIENTE", "local");
    const documento = await dibujar();
    for (const variante of [".etiqueta--ambar", ".etiqueta--petroleo", ".etiqueta--neutra", ".etiqueta--grande", ".abastin--s", ".abastin--m", ".abastin--l"]) {
      expect(documento.querySelector(variante), variante).not.toBeNull();
    }
    const productos = Array.from(documento.querySelectorAll(".tarjeta-ejemplo__nombre")).map((p) => p.textContent ?? "");
    expect(productos.some((p) => p.startsWith("Cemento"))).toBe(true);
    expect(productos.some((p) => p.startsWith("Filtro de aceite"))).toBe(true);
    const actuales = Array.from(documento.querySelectorAll('.pasos-alta [aria-current="step"] .pasos-alta__rotulo')).map((r) => r.textContent);
    expect(new Set(actuales)).toEqual(new Set(["Cuenta", "Tu negocio", "Listo"]));
  });

  test("sin ABASTO_WHATSAPP_AYUDA la ayuda por WhatsApp no se pinta y la muestra lo dice", async () => {
    vi.stubEnv("ABASTO_AMBIENTE", "local");
    vi.stubEnv("ABASTO_WHATSAPP_AYUDA", "");
    const documento = await dibujar();
    expect(documento.querySelector(".ayuda-whatsapp")).toBeNull();
    expect(documento.body.textContent).toContain("ABASTO_WHATSAPP_AYUDA no está definida");
  });

  test("con ?vista=alta muestra el marco del alta a pantalla completa, en el paso pedido", async () => {
    vi.stubEnv("ABASTO_AMBIENTE", "local");
    const documento = await dibujar({ vista: "alta", paso: "2" });
    expect(documento.querySelectorAll(".marco-alta").length).toBe(1);
    expect(documento.querySelector(".muestra")).toBeNull();
    expect(documento.querySelector('.pasos-alta [aria-current="step"] .pasos-alta__rotulo')?.textContent).toBe("Tu negocio");
    expect(documento.querySelector(".marco-alta__panel")).not.toBeNull();
  });

  test("con &panel=no el marco queda sin panel", async () => {
    vi.stubEnv("ABASTO_AMBIENTE", "local");
    const documento = await dibujar({ vista: "alta", paso: "1", panel: "no" });
    expect(documento.querySelector(".marco-alta__panel")).toBeNull();
    expect(documento.querySelector(".marco-alta")?.getAttribute("data-panel")).toBe("no");
  });

  test("el formulario de muestra no envía nada: no hay ningún <form>", async () => {
    vi.stubEnv("ABASTO_AMBIENTE", "local");
    for (const paso of ["1", "2", "3"]) expect((await dibujar({ vista: "alta", paso })).querySelector("form")).toBeNull();
    expect((await dibujar()).querySelector("form")).toBeNull();
  });
});
