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

describe("menú en grupos", () => {
  const grupo = (d: Document, titulo: string) =>
    Array.from(d.querySelectorAll("#lateral .grupo")).find((g) => g.querySelector(".grupo-titulo")?.textContent === titulo);
  const enlacesDe = (g: Element | undefined) => Array.from(g?.querySelectorAll("a") ?? []).map((a) => a.textContent);

  it.each(["administrador", "comprador", "encargado_sucursal", "soporte_lectura", "soporte_escritura"])("%s ve «Ver» con Stock, Ventas, Compras, Indicadores y Prueba con el pasado", (rol) => {
    const g = grupo(menu(rol), "Ver");
    expect(Array.from(g?.querySelectorAll("a") ?? []).map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["Stock", "/stock"],
      ["Ventas", "/ventas"],
      ["Compras", "/compras"],
      ["Indicadores", "/indicadores"],
      ["Prueba con el pasado", "/prueba-con-el-pasado"],
    ]);
    expect(g?.querySelector("ul")?.getAttribute("aria-labelledby")).toBe(g?.querySelector(".grupo-titulo")?.id);
  });

  it("lo diario va primero, en «Comprar»; Configuración y Plan quedan al pie", () => {
    const d = documento(
      renderToStaticMarkup(
        <MarcoFlujo empresa="E" persona="Ana" cargo="Administrador" insignia="Gratis para siempre" rol="administrador" avisoAbastin={null} extras={[{ ruta: "/plan", texto: "Plan y soporte", icono: "plan" }]}>
          <p>contenido</p>
        </MarcoFlujo>,
      ),
    );
    expect(Array.from(d.querySelectorAll("#lateral .grupo-titulo")).map((t) => t.textContent)).toEqual(["Comprar", "Tus datos", "Ver"]);
    expect(enlacesDe(grupo(d, "Comprar"))).toEqual(["Inicio", "Sugerencias", "Órdenes por aprobar", "Órdenes de compra", "Pedidos"]);
    expect(enlacesDe(grupo(d, "Tus datos"))).toEqual(["Cargas", "Productos", "Proveedores"]);
    expect(enlacesDe(d.querySelector("#lateral .grupo--pie") ?? undefined)).toEqual(["Configuración", "Plan y soporte"]);
  });

  it("Abasto es uno solo: el botón de la cabecera (la bandeja se llama «Órdenes por aprobar»)", () => {
    const d = menu("administrador");
    expect(d.querySelector("#lateral .menu button")).toBeNull();
    expect(textos(d)).not.toContain("Abasto te trae");
    expect(d.querySelectorAll('.barra button[aria-label="Abrir Abasto"]')).toHaveLength(1);
  });

  it("el Encargado no tiene Cargas y sus datos siguen en «Tus datos»", () => {
    const d = menu("encargado_sucursal");
    expect(textos(d)).not.toContain("Cargas");
    expect(enlacesDe(grupo(d, "Tus datos"))).toEqual(["Productos", "Proveedores"]);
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

describe("la bienvenida del alta", () => {
  it("en /arranque va el marco del alta, sin el menú de la app ni la cabecera", () => {
    donde.ruta = "/arranque";
    const d = menu("administrador");
    donde.ruta = "/inicio";
    expect(d.querySelector("#lateral")).toBeNull();
    expect(d.querySelector(".barra")).toBeNull();
    expect(d.querySelector(".acceso main#contenido")?.textContent).toBe("contenido");
  });
});
