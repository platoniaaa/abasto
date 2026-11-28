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

function menu(rol: Actor | null): Document {
  const html = renderToStaticMarkup(
    <MarcoFlujo empresa="Empresa Sintética" detalle="x" rol={rol} avisoAbastin={null}>
      <p>contenido</p>
    </MarcoFlujo>,
  );
  return new DOMParser().parseFromString(html, "text/html");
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
