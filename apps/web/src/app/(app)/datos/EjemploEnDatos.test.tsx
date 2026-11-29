import { renderToStaticMarkup } from "react-dom/server";
import { expect, test, vi } from "vitest";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }) }));
vi.mock("next/link", () => ({ default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a> }));
vi.mock("../../../componentes/ejemplo/acciones", () => ({ cargarPlanillaDeEjemplo: vi.fn(), quitarEjemplo: vi.fn() }));
vi.mock("./acciones", () => ({ calcularAhora: vi.fn() }));

import type { SituacionDeDatos } from "../../../lib/ejemplo/cargar";
import { QUITAR_EJEMPLO_DISPONIBLE, TEXTO_SIN_QUITAR } from "../../../lib/ejemplo/quitar";
import { EjemploEnDatos } from "./EjemploEnDatos";

const pintar = (situacion: SituacionDeDatos, extra: { rubro?: "ferreteria" | "repuestos" | null; administra?: boolean; puedeQuitar?: boolean } = {}) =>
  renderToStaticMarkup(<EjemploEnDatos situacion={situacion} rubro={extra.rubro ?? null} administra={extra.administra ?? true} puedeQuitar={extra.puedeQuitar} />);

test("a una empresa sin datos le ofrece el ejemplo de su rubro, con el texto pedido y un solo botón", () => {
  const html = pintar({ tipo: "vacia" }, { rubro: "repuestos" });
  expect(html).toContain("¿No tienes tus planillas a mano?");
  expect(html).toContain("Mira Abasto funcionando con un ejemplo de tu rubro");
  expect(html.match(/<button/g)).toHaveLength(1);
  expect(html).toContain("Ver el ejemplo de mi rubro");
  expect(html).not.toContain("¿Cuál se parece más a tu negocio?");
});

test("si el rubro no es ferretería ni repuestos, deja elegir entre los dos", () => {
  const html = pintar({ tipo: "vacia" });
  expect(html).toContain("¿Cuál se parece más a tu negocio?");
  expect(html).toContain("Ferretería");
  expect(html).toContain("Repuestos");
  expect(html).toContain("Ver el ejemplo de mi rubro");
});

test("no lo ofrece a quien no puede cargar proveedores ni a una empresa con datos propios", () => {
  expect(pintar({ tipo: "vacia" }, { administra: false })).toBe("");
  expect(pintar({ tipo: "propios" })).toBe("");
  expect(pintar({ tipo: "sin_respuesta", mensaje: "x" })).toBe("");
});

test("un ejemplo a medias se puede terminar, con el rubro que ya se había empezado", () => {
  const html = pintar({ tipo: "ejemplo", rubro: "repuestos", completo: false }, { rubro: "ferreteria" });
  expect(html).toContain("El ejemplo quedó a medias");
  expect(html).toContain("Terminar de cargar el ejemplo");
  expect(html).not.toContain("Ver el ejemplo de mi rubro");
});

test("con el ejemplo cargado avisa que los datos son inventados y que subir planillas ahora los mezcla", () => {
  const html = pintar({ tipo: "ejemplo", rubro: "ferreteria", completo: true });
  expect(html).toContain("Estás viendo el ejemplo de una ferretería");
  expect(html).toContain('<span class="etiqueta-ejemplo">Ejemplo</span>');
  expect(html).toContain("se suman a los del ejemplo");
  expect(html).not.toContain("Ver el ejemplo de mi rubro");
});

test("mientras la API no permita quitarlo, lo dice y no muestra un botón que no funciona", () => {
  expect(QUITAR_EJEMPLO_DISPONIBLE).toBe(false);
  const html = pintar({ tipo: "ejemplo", rubro: "ferreteria", completo: true });
  expect(html).toContain(TEXTO_SIN_QUITAR);
  expect(html).not.toContain("<button");
});

test("cuando se pueda quitar, el botón lo ve el Administrador; a los demás se les dice quién puede", () => {
  const admin = pintar({ tipo: "ejemplo", rubro: "ferreteria", completo: true }, { puedeQuitar: true });
  expect(admin).toContain("Quitar el ejemplo y subir mis datos");
  const comprador = pintar({ tipo: "mezcla", rubro: "ferreteria" }, { puedeQuitar: true, administra: false });
  expect(comprador).toContain("mezclados con los tuyos");
  expect(comprador).toContain("Un administrador de tu empresa puede quitarlo.");
  expect(comprador).not.toContain("<button");
});
