// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { expect, test, vi } from "vitest";

const donde = vi.hoisted(() => ({ ruta: "/plataforma" }));
vi.mock("next/navigation", () => ({ usePathname: () => donde.ruta }));
vi.mock("../(app)/acciones", () => ({ salir: vi.fn() }));

import { MarcoPlataforma } from "./MarcoPlataforma";

function panel(abiertas = 0): Document {
  const html = renderToStaticMarkup(
    <MarcoPlataforma nombre="Fundador de Prueba" abiertas={abiertas}>
      <p>contenido</p>
    </MarcoPlataforma>,
  );
  expect(html).not.toMatch(/\sstyle="/);
  return new DOMParser().parseFromString(html, "text/html");
}

const actual = (d: Document) => Array.from(d.querySelectorAll('#lateral a[aria-current="page"]')).map((a) => a.textContent);

test("el panel del fundador usa el mismo armazón: un ícono decorativo por entrada y el menú que se abre con el botón", () => {
  const d = panel();
  const entradas = Array.from(d.querySelectorAll("#lateral .menu a"));
  expect(entradas.map((e) => e.textContent)).toEqual(["Empresas", "Solicitudes", "Precios", "Cobros", "Agenda", "WhatsApp", "Tareas automáticas"]);
  for (const e of entradas) {
    const iconos = e.querySelectorAll("svg");
    expect(iconos.length, e.textContent ?? "").toBe(1);
    expect(iconos[0]?.getAttribute("aria-hidden")).toBe("true");
    expect(iconos[0]?.getAttribute("stroke-width")).toBe("1.75");
  }
  const boton = d.querySelector(".barra .btn-menu");
  expect(boton?.getAttribute("aria-controls")).toBe("lateral");
  expect(boton?.getAttribute("aria-expanded")).toBe("false");
  expect(d.querySelector("nav#lateral")?.className).toBe("lateral");
});

test("la entrada activa sigue la ruta: «Empresas» es también la ficha de una empresa", () => {
  expect(actual(panel())).toEqual(["Empresas"]);
  donde.ruta = "/plataforma/empresas/e1";
  expect(actual(panel())).toEqual(["Empresas"]);
  donde.ruta = "/plataforma/solicitudes";
  expect(actual(panel())).toEqual(["Solicitudes"]);
  donde.ruta = "/plataforma/tareas";
  expect(actual(panel())).toEqual(["Tareas automáticas"]);
  donde.ruta = "/plataforma";
});

test("presenta quién eres y tu rol sin puntos medios, y las solicitudes abiertas en una etiqueta", () => {
  const d = panel(4);
  expect(d.querySelector(".barra .empresa")?.textContent).toBe("Panel del fundador");
  expect(Array.from(d.querySelectorAll(".barra .rol span")).map((s) => s.textContent)).toEqual(["Fundador de Prueba", "Super-admin"]);
  expect(d.querySelector(".barra")?.textContent).not.toContain("·");
  expect(d.querySelector(".pie")?.textContent).not.toContain("·");
  const solicitudes = d.querySelector('#lateral a[href="/plataforma/solicitudes"] .contador');
  expect(solicitudes?.textContent).toBe("4");
  expect(solicitudes?.getAttribute("aria-label")).toBe("4 abiertas");
  expect(panel(0).querySelector(".contador")).toBeNull();
});
