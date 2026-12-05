// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Tablero } from "../tablero";

const llamarApi = vi.fn();
const sesion = { rol: "administrador" };
vi.mock("../../../lib/api", () => ({ llamarApi: (ruta: string) => llamarApi(ruta) }));
vi.mock("../../../lib/auth/sesion", () => ({ sesionActual: async () => ({ nombre: "Juan Pérez" }) }));
vi.mock("../../../lib/rol", async () => {
  const { puede } = await vi.importActual<typeof import("../../../lib/permisos")>("../../../lib/permisos");
  return { rolActual: async () => sesion.rol, puedo: async (accion: Parameters<typeof puede>[0]) => puede(accion, sesion.rol) };
});
vi.mock("../../../lib/ayuda", () => ({ enlaceWhatsApp: (mensaje?: string) => `https://wa.me/56900000000?text=${encodeURIComponent(mensaje ?? "")}` }));
vi.mock("../acciones", () => ({ calcular: vi.fn() }));
// Las tarjetas de Abasto piden sus propios datos: aquí se prueba el tablero.
vi.mock("../abastin/Matutino", () => ({ MensajeMatutino: () => null }));
vi.mock("../abastin/Resumen", () => ({ AbastinPropone: () => null }));
vi.mock("../abastin/PasoWhatsapp", () => ({ PasoWhatsapp: () => null }));
vi.mock("./PreguntasRecepcion", () => ({ PreguntasRecepcion: () => null }));

import Inicio from "./page";
import { pasosDeInicio, saludo } from "./PrimerosPasos";

const VACIO: Tablero = {
  datos: { empresa: "Ferretería Los Aromos", proveedores: 0, productos: 0, ventas: 0, ventas_hasta: null, stock: 0, stock_fecha: null },
  corrida: null,
  semaforo: null,
  indicadores: null,
  indicadores_04: [],
  salud: { color: "rojo", dias_sin_stock: null, negativos: 0, total: 0, fraccion_negativos: 0 },
  borradores: [],
};

const CON_CALCULO: Tablero = {
  ...VACIO,
  datos: { empresa: "Ferretería Los Aromos", proveedores: 3, productos: 120, ventas: 5400, ventas_hasta: "2026-11-27", stock: 120, stock_fecha: "2026-11-27" },
  corrida: { fecha_corte: "2026-11-27", creado_en: "2026-11-28T11:15:00Z", dias_ventana: 90 },
  semaforo: {
    total: 120, riesgo: 14, en_cero: 3, sobrestock: 9, en_rango: 97, plata_exceso: 380000, compra: 1240000,
    productos_compra: 22, proveedores_compra: 3, ya_en_orden: 0, inventario: 9000000, negativos: 0,
  },
  salud: { color: "verde", dias_sin_stock: 0, negativos: 0, total: 120, fraccion_negativos: 0 },
};

const SIN_AHORRO = { ok: false, estado: 404, error: { codigo: "X", mensaje: "No hay" }, cabeceras: new Headers() };

function responder(t: Tablero) {
  llamarApi.mockImplementation(async (ruta: string) =>
    ruta === "/api/v1/indicadores/tablero" ? { ok: true, estado: 200, datos: t, cabeceras: new Headers() } : SIN_AHORRO,
  );
}

async function dibujar(t: Tablero, params: Record<string, string> = {}) {
  responder(t);
  const html = renderToStaticMarkup(await Inicio({ searchParams: Promise.resolve(params) }));
  return { html, doc: new DOMParser().parseFromString(html, "text/html") };
}

beforeEach(() => {
  llamarApi.mockReset();
  sesion.rol = "administrador";
});

describe("Inicio el primer día", () => {
  it("en vez de ceros y guiones, Abasto saluda y está la lista de pasos con su avance", async () => {
    const { html, doc } = await dibujar(VACIO);
    expect(doc.querySelector(".globo-abastin__titulo")?.textContent).toBe("Hola, Juan. Te faltan 2 pasos para ver qué comprar esta semana.");
    expect(doc.querySelector(".globo-abastin")?.textContent).toContain("Sube tus planillas y calculo tus compras.");
    expect(doc.querySelector(".lista-pasos__titulo")?.textContent).toBe("Deja lista tu empresa");
    expect(doc.querySelector(".lista-pasos__avance")?.textContent).toBe("2 de 4 pasos hechos");
    expect([...doc.querySelectorAll(".lista-pasos__nombre")].map((p) => p.textContent)).toEqual([
      "Crea tu cuenta (hecho)",
      "Registra tu empresa (hecho)",
      "Sube tus planillas",
      "Revisa tu primera sugerencia de compra",
    ]);
    // El ejemplo del rubro va aparte, sin contar como paso, y lleva a Cargas; el botón principal (relleno) es subir las planillas.
    expect(doc.querySelector('.inicio-vacio__ejemplo a[href="/datos#t-ejemplo"]')?.textContent).toBe("Mira un ejemplo");
    expect(doc.querySelector('a.boton--primario[href="/datos"]')?.textContent).toBe("Subir mis planillas");
    // En el piloto, el detalle dice lo mismo que el aviso de Cargas (no pide datos de clientes reales).
    const detalle = [...doc.querySelectorAll(".lista-pasos__paso")].find((p) => p.textContent?.includes("Sube tus planillas"));
    expect(detalle?.querySelector(".lista-pasos__detalle")?.textContent).toContain("sin datos de tus clientes");
    expect(html).not.toContain("Todavía no hay cálculo");
    expect(html).not.toContain("—");
    expect(html).not.toContain("0 de 0");
    expect(html).not.toContain("0 filas");
    expect(html).not.toContain("Datos con problemas");
  });

  it("al Comprador no le ofrece el ejemplo: no puede cargarlo y en Cargas no lo vería", async () => {
    sesion.rol = "comprador";
    const { doc } = await dibujar(VACIO);
    expect(doc.querySelector(".inicio-vacio__ejemplo")).toBeNull();
  });

  it("con alguna planilla arriba ya no ofrece el ejemplo", async () => {
    const { doc } = await dibujar({ ...VACIO, datos: { ...VACIO.datos, proveedores: 4 } });
    expect(doc.querySelector(".inicio-vacio__ejemplo")).toBeNull();
  });

  it("la ayuda por WhatsApp ofrece sacar las planillas", async () => {
    const { doc } = await dibujar(VACIO);
    const ayuda = doc.querySelector("a.ayuda-whatsapp");
    expect(ayuda?.querySelector(".ayuda-whatsapp__texto")?.textContent).toBe("¿Te ayudo a sacar tus planillas?");
  });

  it("con algunas planillas arriba dice cuántas lleva y cuáles faltan", async () => {
    const { doc } = await dibujar({ ...VACIO, datos: { ...VACIO.datos, proveedores: 4, productos: 80 } });
    const detalle = [...doc.querySelectorAll(".lista-pasos__paso")].find((p) => p.textContent?.includes("Sube tus planillas"));
    expect(detalle?.querySelector(".lista-pasos__detalle")?.textContent).toBe("Llevas 2 de 4. Te faltan ventas y stock.");
  });

  it("con las cuatro planillas listas, solo queda calcular y el avance sigue sobre 4", async () => {
    const { doc } = await dibujar({ ...VACIO, datos: CON_CALCULO.datos });
    expect(doc.querySelector(".globo-abastin__titulo")?.textContent).toBe("Hola, Juan. Tus planillas están listas.");
    expect(doc.querySelector(".lista-pasos__avance")?.textContent).toBe("3 de 4 pasos hechos");
    expect(doc.body.textContent).not.toContain("Mira el ejemplo");
    expect(doc.querySelector(".inicio-vacio__calcular button")?.textContent).toBe("Calcular mis compras");
    expect(doc.querySelector("a.ayuda-whatsapp")).toBeNull();
  });

  it("quien no puede calcular ve a quién pedírselo, sin botón", async () => {
    sesion.rol = "encargado_sucursal";
    const { doc } = await dibujar({ ...VACIO, datos: CON_CALCULO.datos });
    expect(doc.querySelector(".inicio-vacio__calcular")).toBeNull();
    expect(doc.body.textContent).toContain("Pídele a un Administrador que calcule tus compras.");
  });

  it("los pasos: uno pendiente se dice en singular", () => {
    const pasos = pasosDeInicio({ datos: { ...VACIO.datos, proveedores: 1, productos: 1, ventas: 1 }, corrida: null });
    expect(saludo("", pasos.slice(0, 3).map((p) => ({ ...p, hecho: true })).concat(pasos.slice(3)), false).titulo).toBe(
      "Hola. Te falta 1 paso para ver qué comprar esta semana.",
    );
  });
});

describe("Inicio con cálculo", () => {
  it("lo primero es la plata: «Esta semana compra $X a N proveedores», con lo que entrega el motor", async () => {
    const { doc } = await dibujar(CON_CALCULO);
    const compra = doc.querySelector(".tarjeta.principal");
    expect(compra?.querySelector("h2")?.textContent).toBe("Esta semana compra $1.240.000 a 3 proveedores");
    expect(compra?.querySelector(".inicio-compra__cifra")?.textContent).toBe("$1.240.000");
    expect(compra?.textContent).toContain("Son 22 productos");
    // Es la primera sección del tablero, antes del semáforo.
    const secciones = [...doc.querySelectorAll(".inicio > section")].map((s) => s.getAttribute("aria-labelledby"));
    expect(secciones.slice(0, 2)).toEqual(["t-comprar", "t-sem"]);
  });

  it("con los datos atrasados, la insignia dice qué falla y lleva a Cargas (sin jerga en un title)", async () => {
    const { html, doc } = await dibujar({ ...CON_CALCULO, salud: { color: "rojo", dias_sin_stock: 8, negativos: 0, total: 120, fraccion_negativos: 0 } });
    const insignia = doc.querySelector("a.chip.rojo");
    expect(insignia?.getAttribute("href")).toBe("/datos");
    expect(insignia?.textContent).toBe("Tu stock tiene 8 días: sube el de hoy");
    expect(html).not.toContain("Insignia de salud");
  });

  it("el semáforo dice qué está por quebrarse y qué sobra, sin flechas ni puntos medios", async () => {
    const { html, doc } = await dibujar(CON_CALCULO);
    const luces = [...doc.querySelectorAll(".luz")].map((l) => [l.querySelector(".n")?.textContent, l.querySelector("strong")?.textContent]);
    expect(luces).toEqual([
      ["14", "Por quebrarse"],
      ["9", "Te sobran"],
      ["97", "En rango"],
    ]);
    expect(html).toContain("$380.000 de plata parada de más");
    expect(html).not.toContain("→");
    expect(html).not.toContain(" · ");
  });

  it("las órdenes en borrador van junto a la compra de la semana", async () => {
    const borradores = [1, 2, 3, 4].map((n) => ({ id: `o${n}`, numero: n, proveedor: `Proveedor ${n}`, sucursal: "Casa matriz", total: 100000 * n }));
    const { doc } = await dibujar({ ...CON_CALCULO, borradores });
    const compra = doc.querySelector(".tarjeta.principal");
    expect(compra?.classList.contains("inicio-compra--con-ordenes")).toBe(true);
    expect(compra?.querySelectorAll(".inicio-compra__ordenes li")).toHaveLength(3);
    expect(compra?.querySelector('a[href="/ordenes"]')?.textContent).toBe("Ver las 4 órdenes en borrador");
  });

  it("sin órdenes en borrador no deja un hueco: la compra ocupa la tarjeta sola", async () => {
    const { doc } = await dibujar(CON_CALCULO);
    expect(doc.querySelector(".inicio-compra__ordenes")).toBeNull();
    expect(doc.body.textContent).not.toContain("No tienes órdenes de compra en borrador");
  });

  it("si el motor no sugiere compras, lo dice en vez de mostrar $0", async () => {
    const { html } = await dibujar({ ...CON_CALCULO, semaforo: { ...CON_CALCULO.semaforo!, compra: 0, productos_compra: 0, proveedores_compra: 0 } });
    expect(html).toContain("Esta semana no hay compras nuevas que hacer");
    expect(html).not.toContain("$0");
  });

  it("lo que habrías ahorrado sube: va justo después del semáforo, con el botón para calcularlo", async () => {
    llamarApi.mockImplementation(async (ruta: string) =>
      ruta === "/api/v1/indicadores/tablero"
        ? { ok: true, estado: 200, datos: CON_CALCULO, cabeceras: new Headers() }
        : { ok: true, estado: 200, datos: { disponible: false, partes: [] }, cabeceras: new Headers() },
    );
    const doc = new DOMParser().parseFromString(renderToStaticMarkup(await Inicio({ searchParams: Promise.resolve({}) })), "text/html");
    const secciones = [...doc.querySelectorAll(".inicio > section")].map((s) => s.getAttribute("aria-labelledby"));
    expect(secciones.slice(0, 3)).toEqual(["t-comprar", "t-sem", "t-ahorro"]);
  });

  it("los datos muestran solo lo que hay, sin «0 de 0»", async () => {
    const { html } = await dibujar(CON_CALCULO);
    expect(html).toContain("Ventas hasta el 27-11-2026");
    expect(html).not.toContain("stock negativo");
    expect(html).not.toContain("0 de 0");
  });
});
