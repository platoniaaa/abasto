// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

vi.mock("next/link", () => ({ default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a> }));
vi.mock("../acciones", () => ({ armarOrdenes: vi.fn() }));

import { Lista, type Sugerencia, enlaceModelos } from "./Lista";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
});

afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
});

const BASE: Sugerencia = {
  id: "s1", codigo: "AR-1", descripcion: "Producto Uno", sucursal: "Casa matriz", proveedor: "Proveedor Uno", dd: 3,
  stock_fisico: 0, transito: 0, nivel_objetivo: 30, sugerido: 20, costo_unitario_clp: 1000, es_riesgo_quiebre: true,
  dias_para_agotar: 0, exceso: 0, motivo_texto: "Te falta para llegar a tu nivel objetivo.", explicacion: [],
  cantidad_ajustada: null, motivo_ajuste: null, cantidad_final: 20, es_referencial: false, banda_historia: "verde",
};
const ROJA: Sugerencia = { ...BASE, id: "s2", codigo: "AR-2", descripcion: "Producto Dos", es_referencial: true, banda_historia: "rojo" };

const casilla = (etiqueta: string) => contenedor.querySelector<HTMLInputElement>(`input[aria-label="${etiqueta}"]`);
const ocultos = (nombre: string) => [...contenedor.querySelectorAll<HTMLInputElement>(`input[type=hidden][name=${nombre}]`)].map((x) => x.value);

test("la provisional no se elige hasta marcar «Entiendo que es provisional», y elegir todo no la marca", () => {
  act(() => raiz.render(<Lista sugerencias={[BASE, ROJA]} filtro={undefined} puedeArmar />));
  expect(contenedor.textContent).toContain("Abasto sugiere, tú decides: nada se pide sin tu aprobación.");
  expect(contenedor.textContent).toContain("Provisional");
  expect(casilla("Elegir Producto Dos")?.disabled).toBe(true);

  act(() => casilla("Elegir todos los visibles")?.click());
  expect(ocultos("sugerencia")).toEqual(["s1"]);
  expect(ocultos("provisional")).toEqual([]);

  const entiendo = [...contenedor.querySelectorAll("label")].find((l) => l.textContent === "Entiendo que es provisional")?.querySelector("input");
  act(() => entiendo?.click());
  expect(casilla("Elegir Producto Dos")?.disabled).toBe(false);
  act(() => casilla("Elegir Producto Dos")?.click());
  expect(ocultos("sugerencia")).toEqual(["s1", "s2"]);
  expect(ocultos("provisional")).toEqual(["s2"]);

  act(() => entiendo?.click()); // desmarcar la casilla saca el producto de la orden
  expect(ocultos("sugerencia")).toEqual(["s1"]);
});

test("etiquetas por historia: sin datos, provisional y sin temporada; verde no muestra nada", () => {
  const filas = [
    { ...BASE, id: "a", banda_historia: "sin_datos" as const, cantidad_final: 0, sugerido: 0 },
    { ...BASE, id: "b", banda_historia: "amarillo" as const },
    { ...BASE, id: "c", banda_historia: null },
  ];
  act(() => raiz.render(<Lista sugerencias={filas} filtro="todos" puedeArmar={false} />));
  const texto = contenedor.textContent ?? "";
  expect(texto).toContain("Sin datos");
  expect(texto).toContain("Sin temporada");
  expect(texto).not.toContain("Provisional");
});

test("«Cambiar modelo a estos {n}» lleva los productos elegidos, sin repetir los de otra sucursal", () => {
  const filas = [
    { ...BASE, producto_id: "p1" },
    { ...BASE, id: "s3", sucursal: "Bodega", producto_id: "p1" },
    { ...BASE, id: "s4", codigo: "AR-4", descripcion: "Producto Cuatro", producto_id: "p4", modelo_elegido_por_ti: true },
  ];
  expect(enlaceModelos(filas, new Set(["s1", "s3", "s4"]))).toEqual({ href: "/sugerencias/modelos?p=p1&p=p4", n: 2 });
  expect(enlaceModelos(filas, new Set())).toBeNull();
  act(() => raiz.render(<Lista sugerencias={filas} filtro={undefined} puedeArmar puedeCambiarModelo />));
  expect(contenedor.textContent).toContain("Modelo elegido por ti");
  expect(contenedor.textContent).not.toContain("Cambiar modelo a estos");
  act(() => casilla("Elegir todos los visibles")?.click());
  const enlace = [...contenedor.querySelectorAll("a")].find((a) => a.textContent === "Cambiar modelo a estos 2");
  expect(enlace?.getAttribute("href")).toBe("/sugerencias/modelos?p=p1&p=p4");
});

test("sin permiso de editar el motor no aparece «Cambiar modelo»", () => {
  act(() => raiz.render(<Lista sugerencias={[{ ...BASE, producto_id: "p1" }]} filtro={undefined} puedeArmar />));
  act(() => casilla("Elegir todos los visibles")?.click());
  expect(contenedor.textContent).not.toContain("Cambiar modelo a estos");
});

test("la tabla agrupa columnas para caber sin desplazarse: lo que tienes con lo que viene, la cobertura con la venta y lo ajustado con lo sugerido", () => {
  const ajustada: Sugerencia = { ...BASE, transito: 5, cantidad_ajustada: 24, motivo_ajuste: "Viene la temporada", cantidad_final: 24 };
  act(() => raiz.render(<Lista sugerencias={[ajustada]} filtro={undefined} puedeArmar={false} />));
  const tabla = contenedor.querySelector(".tabla-sug table");
  expect([...(tabla?.querySelectorAll("thead th") ?? [])].map((th) => th.textContent)).toEqual(["Producto", "Tienes", "Te alcanza", "Lo que conviene tener", "A comprar", "Valor", "Motivo"]);
  const celdas = [...(tabla?.querySelectorAll("tbody td") ?? [])].map((td) => td.textContent);
  expect(celdas[0]).toContain("Proveedor Uno");
  expect(celdas[1]).toBe("0 u5 u en camino");
  expect(celdas[2]).toBe("0 dvende 3 al día");
  expect(celdas[4]).toBe("24 ullena hasta 30 uAbasto sugirió 20 u. Viene la temporada");
  expect(contenedor.textContent).not.toContain(" · ");
});

test("lo que se repite en todas las filas va una vez: «Sin temporada» como nota y el motivo sobre la tabla", () => {
  const filas = [
    { ...BASE, id: "a", banda_historia: "amarillo" as const },
    { ...BASE, id: "b", codigo: "AR-B", banda_historia: "amarillo" as const },
  ];
  act(() => raiz.render(<Lista sugerencias={filas} filtro={undefined} puedeArmar={false} />));
  expect(contenedor.querySelectorAll(".chip.amarillo")).toHaveLength(0); // el ámbar del semáforo no se usa para la confianza
  expect([...contenedor.querySelectorAll(".chip")].map((c) => c.textContent)).not.toContain("Sin temporada");
  expect(contenedor.textContent).toContain("Sin temporada: con menos de un año de ventas no ajusto por temporada.");
  expect(contenedor.textContent).toContain("Para todos: Te falta para llegar a tu nivel objetivo.");
  expect(contenedor.querySelector(".sug-lista--motivo-comun")).not.toBeNull();
});

test("la barra de los elegidos va al final de la lista (fija abajo) y su botón se rellena al elegir", () => {
  act(() => raiz.render(<Lista sugerencias={[BASE]} filtro={undefined} puedeArmar />));
  const barra = contenedor.querySelector(".sug-lista > form.sug-barra");
  expect(barra?.querySelector("button")?.className).toBe("btn sec2");
  act(() => casilla("Elegir Producto Uno")?.click());
  expect(barra?.textContent).toContain("1 elegidos, por $20.000");
  expect(barra?.querySelector("button")?.className).toBe("btn");
});

test("en el celular los filtros se pliegan tras un botón", () => {
  act(() => raiz.render(<Lista sugerencias={[BASE]} filtro={undefined} puedeArmar={false} />));
  const boton = contenedor.querySelector<HTMLButtonElement>(".sug-ver-filtros");
  expect(boton?.getAttribute("aria-expanded")).toBe("false");
  expect(contenedor.querySelector("#sug-filtros")?.classList.contains("sug-filtros--cerrados")).toBe(true);
  act(() => boton?.click());
  expect(contenedor.querySelector("#sug-filtros")?.classList.contains("sug-filtros--cerrados")).toBe(false);
});
