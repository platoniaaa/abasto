// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

const donde = vi.hoisted(() => ({ ruta: "/inicio" }));
vi.mock("next/navigation", () => ({ usePathname: () => donde.ruta }));
vi.mock("./acciones", () => ({ salir: vi.fn() }));
vi.mock("./perfil/acciones_push", () => ({ consultarSuscripcion: vi.fn(), quitarSuscripcion: vi.fn() }));
vi.mock("./PanelAbastin", () => ({ PanelAbastin: () => null, abrirAbastin: vi.fn() }));
vi.mock("../../componentes/app/InvitacionInstalar", () => ({ InvitacionInstalar: () => null }));

import type { Actor } from "../../lib/permisos";
import { MarcoFlujo } from "./MarcoFlujo";

function armazon(rol: Actor | null, noLeidos = 0): string {
  return renderToStaticMarkup(
    <MarcoFlujo empresa="Empresa Sintética" persona="Ana Pérez" cargo="Comprador" insignia="Gratis" rol={rol} noLeidos={noLeidos} avisoAbastin={null}>
      <p>contenido</p>
    </MarcoFlujo>,
  );
}

const documento = (html: string) => new DOMParser().parseFromString(html, "text/html");

function menu(rol: Actor | null): Document {
  return documento(armazon(rol));
}

const textos = (d: Document) => Array.from(d.querySelectorAll("#lateral a, #lateral .grupo-titulo")).map((a) => a.textContent);

describe("menú «Ver»", () => {
  it.each(["administrador", "comprador", "encargado_sucursal", "soporte_lectura", "soporte_escritura"])("%s ve el grupo «Ver» con Stock, Ventas y Compras", (rol) => {
    const grupo = menu(rol).querySelector("#lateral .grupo");
    expect(grupo?.querySelector(".grupo-titulo")?.textContent).toBe("Ver");
    expect(Array.from(grupo?.querySelectorAll("a") ?? []).map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Stock", "/stock"], ["Ventas", "/ventas"], ["Compras", "/compras"]]);
    expect(grupo?.querySelector("ul")?.getAttribute("aria-labelledby")).toBe(grupo?.querySelector(".grupo-titulo")?.id);
  });

  it("va después de Cargas y antes de Órdenes de compra, que se mantiene", () => {
    const lista = textos(menu("administrador"));
    const i = lista.indexOf("Cargas");
    expect(lista.slice(i, i + 6)).toEqual(["Cargas", "Ver", "Stock", "Ventas", "Compras", "Órdenes de compra"]);
  });

  it("el Encargado no tiene Cargas y ve «Ver» en el mismo lugar", () => {
    const lista = textos(menu("encargado_sucursal"));
    expect(lista).not.toContain("Cargas");
    const i = lista.indexOf("Ver");
    expect(lista.slice(i - 1, i + 5)).toEqual(["Prueba con el pasado", "Ver", "Stock", "Ventas", "Compras", "Órdenes de compra"]);
  });

  it("sin permiso de ver productos no aparece; sin rol (soporte) sí", () => {
    expect(textos(menu("super_admin"))).not.toContain("Stock");
    expect(textos(menu("super_admin"))).not.toContain("Ver");
    expect(textos(menu(null))).toContain("Stock");
  });

  it("Productos va antes de Proveedores y lo ve quien ve productos", () => {
    const lista = textos(menu("encargado_sucursal"));
    expect(lista.indexOf("Productos")).toBe(lista.indexOf("Proveedores") - 1);
    expect(menu("comprador").querySelector('a[href="/productos"]')?.textContent).toBe("Productos");
  });

  it("marca la pantalla en la que está", () => {
    donde.ruta = "/stock";
    expect(menu("comprador").querySelector('a[href="/stock"]')?.getAttribute("aria-current")).toBe("page");
    donde.ruta = "/inicio";
  });
});

describe("armazón del sistema visual", () => {
  it("cada entrada del menú lleva un ícono decorativo y su texto sigue siendo solo el nombre", () => {
    const d = menu("administrador");
    const entradas = Array.from(d.querySelectorAll("#lateral .menu a, #lateral .menu button"));
    expect(entradas.length).toBeGreaterThan(12);
    for (const e of entradas) {
      const iconos = e.querySelectorAll("svg");
      expect(iconos.length, e.textContent ?? "").toBe(1);
      expect(iconos[0]?.getAttribute("aria-hidden")).toBe("true");
      expect(iconos[0]?.getAttribute("stroke-width")).toBe("1.75");
    }
    expect(d.querySelector('#lateral .menu a[href="/inicio"]')?.textContent).toBe("Inicio");
  });

  it("la cabecera presenta la empresa con la insignia del plan y, aparte, quién eres y tu rol, sin unirlos con puntos medios", () => {
    const d = menu("comprador");
    expect(d.querySelector(".barra .empresa")?.textContent).toBe("Empresa Sintética");
    expect(d.querySelector(".barra .identidad-empresa .chip")?.textContent).toBe("Gratis");
    expect(Array.from(d.querySelectorAll(".barra .rol span")).map((s) => s.textContent)).toEqual(["Ana Pérez", "Comprador"]);
    expect(d.querySelector(".barra")?.textContent).not.toContain("·");
    expect(d.querySelector(".pie")?.textContent).not.toContain("·");
    // En el celular la cabecera solo deja el nombre de la empresa: lo mismo va al pie del menú.
    expect(Array.from(d.querySelectorAll("#lateral .pie-lat span")).map((s) => s.textContent)).toEqual(["Ana Pérez", "Comprador", "Gratis"]);
  });

  it("los avisos sin leer van en una etiqueta y el enlace se sigue llamando «Avisos (n)»", () => {
    const sin = documento(armazon("comprador"));
    expect(sin.querySelector('.barra a[href="/avisos"]')?.getAttribute("aria-label")).toBe("Avisos");
    expect(sin.querySelector(".contador")).toBeNull();
    const enlace = documento(armazon("comprador", 12)).querySelector('.barra a[href="/avisos"]');
    expect(enlace?.getAttribute("aria-label")).toBe("Avisos (9+)");
    expect(enlace?.querySelector(".contador")?.textContent).toBe("9+");
    expect(enlace?.querySelector(".contador")?.getAttribute("aria-hidden")).toBe("true");
  });

  it("el botón del menú sigue controlando el panel lateral y nada lleva estilos en línea", () => {
    const html = armazon("administrador");
    const boton = documento(html).querySelector(".barra .btn-menu");
    expect(boton?.getAttribute("aria-controls")).toBe("lateral");
    expect(boton?.getAttribute("aria-expanded")).toBe("false");
    expect(documento(html).querySelector("nav#lateral")?.className).toBe("lateral");
    expect(html).not.toMatch(/\sstyle="/);
  });
});
