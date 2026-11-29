// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type { EstadoRegistro } from "./estado";
import { FormularioNegocio } from "./FormularioNegocio";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const accion = vi.fn<(previo: EstadoRegistro, datos: FormData) => Promise<EstadoRegistro>>();
const vista = (plan: string | null = null) => <FormularioNegocio clave="clave-1" accion={accion} plan={plan} />;
let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  accion.mockReset();
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
  act(() => raiz.render(vista()));
});
afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
});

const nombre = () => contenedor.querySelector<HTMLInputElement>("#empresa")!;
const opcion = (grupo: string, valor: string) => contenedor.querySelector<HTMLInputElement>(`input[name=${grupo}][value=${valor}]`)!;
async function crear(empresa: string, rubro?: string, sistema?: string) {
  nombre().value = empresa;
  if (rubro) act(() => opcion("rubro", rubro).click());
  if (sistema) act(() => opcion("sistema", sistema).click());
  await act(async () => nombre().form!.requestSubmit());
}
const respuesta = (cambios: Partial<EstadoRegistro>): EstadoRegistro => ({ error: null, campo: null, empresa: "Los Aromos", rubro: "ferreteria", sistema: "", clave: "clave-1", ...cambios });

test("una sola pantalla: nombre, rubro y ventas van con la clave en un solo envío de «Crear mi empresa»", async () => {
  accion.mockResolvedValue(respuesta({}));
  await crear("Los Aromos", "repuestos", "cuaderno");
  expect(accion).toHaveBeenCalledTimes(1);
  const datos = accion.mock.calls[0]![1];
  expect([datos.get("empresa"), datos.get("rubro"), datos.get("sistema"), datos.get("clave")]).toEqual(["Los Aromos", "repuestos", "cuaderno", "clave-1"]);
  expect([...contenedor.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Crear mi empresa"]);
});

test("dónde registra sus ventas es opcional", async () => {
  accion.mockResolvedValue(respuesta({}));
  await crear("Los Aromos", "ferreteria");
  expect(accion.mock.calls[0]![1].get("sistema")).toBeNull();
});

test("el rubro es un grupo de radio con su pregunta, y las cuatro tarjetas tienen ícono y nombre", () => {
  const grupo = contenedor.querySelector("fieldset.negocio-rubros")!;
  expect(grupo.querySelector("legend")!.textContent).toBe("¿A qué se dedica tu empresa?");
  const opciones = [...grupo.querySelectorAll("label")];
  expect(opciones.map((o) => o.textContent)).toEqual(["Ferretería", "Repuestos automotrices", "Distribuidora", "Otro"]);
  for (const o of opciones) {
    expect(o.querySelector("input[type=radio][name=rubro]")).toBeTruthy();
    expect(o.querySelector("svg[aria-hidden=true]")).toBeTruthy();
  }
  const ventas = contenedor.querySelector("fieldset.negocio-ventas")!;
  expect(ventas.querySelector("legend")!.textContent).toBe("¿Dónde registras tus ventas? (opcional)");
  expect([...ventas.querySelectorAll("label")].map((o) => o.textContent)).toEqual(["Sistema de ventas", "Excel", "Cuaderno", "Otro", "Prefiero no decir"]);
  // Lo opcional se puede volver a dejar sin responder: «Prefiero no decir» va vacío.
  expect(ventas.querySelector<HTMLInputElement>("label:last-child input")?.value).toBe("");
});

test("sin rubro no se envía: el error queda junto al grupo y el foco en la primera opción", async () => {
  await crear("Los Aromos");
  expect(accion).not.toHaveBeenCalled();
  expect(contenedor.querySelector("#rubro-error")?.textContent).toBe("Elige a qué se dedica tu empresa.");
  expect(contenedor.querySelector("fieldset.negocio-rubros")!.getAttribute("aria-describedby")).toBe("rubro-error");
  expect(document.activeElement).toBe(opcion("rubro", "ferreteria"));
  // Cada radio dice que hay un error y cuál: el lector de pantalla lo anuncia al caer el foco en él.
  expect(contenedor.querySelector(".negocio-rubros__grilla[role=radiogroup]")?.getAttribute("aria-invalid")).toBe("true");
  expect(opcion("rubro", "ferreteria").getAttribute("aria-describedby")).toBe("rubro-error");
  act(() => opcion("rubro", "otro").click());
  expect(contenedor.querySelector("#rubro-error")).toBeNull(); // elegir lo limpia
});

test("un nombre fuera de 2 a 80 letras no se envía y el foco vuelve al nombre", async () => {
  await crear(" a ", "ferreteria");
  expect(accion).not.toHaveBeenCalled();
  expect(contenedor.querySelector("#empresa-error")?.textContent).toContain("2 a 80");
  expect(nombre().getAttribute("aria-invalid")).toBe("true");
  expect(document.activeElement).toBe(nombre());
});

test("un error de la API se muestra arriba del botón, conserva lo escrito y elegido, y el reintento lleva la clave nueva", async () => {
  accion.mockResolvedValue(respuesta({ error: "No pudimos crear tu empresa. Prueba de nuevo.", rubro: "repuestos", sistema: "excel", clave: "clave-2" }));
  await crear("Los Aromos", "repuestos", "excel");
  const aviso = contenedor.querySelector("[role=alert]")!;
  expect(aviso.textContent).toBe("No pudimos crear tu empresa. Prueba de nuevo.");
  expect(document.activeElement).toBe(aviso);
  expect(nombre().value).toBe("Los Aromos");
  expect(opcion("rubro", "repuestos").checked).toBe(true);
  expect(opcion("sistema", "excel").checked).toBe(true);
  await act(async () => nombre().form!.requestSubmit());
  expect(accion.mock.calls[1]![1].get("clave")).toBe("clave-2");
});

test("un rechazo del nombre se muestra junto al nombre, no arriba", async () => {
  accion.mockResolvedValue(respuesta({ error: "Ese nombre no se puede usar.", campo: "empresa", clave: "clave-2" }));
  await crear("Los Aromos", "ferreteria");
  expect(contenedor.querySelector("#empresa-error")?.textContent).toBe("Ese nombre no se puede usar.");
  expect(contenedor.querySelector("[role=alert]")).toBeNull();
  expect(document.activeElement).toBe(nombre());
});

test("mientras crea, el botón no se vuelve a apretar y Abastín avisa", async () => {
  let terminar: (e: EstadoRegistro) => void = () => {};
  accion.mockImplementation(() => new Promise((r) => (terminar = r)));
  await crear("Los Aromos", "ferreteria");
  expect(contenedor.querySelector<HTMLButtonElement>("button[type=submit]")!.disabled).toBe(true);
  expect(contenedor.textContent).toContain("Creando tu empresa");
  await act(async () => terminar(respuesta({ error: "x" })));
});

test("sin JavaScript queda un formulario normal, gratis para siempre y sin días de prueba", () => {
  const html = renderToStaticMarkup(vista());
  expect(html).toContain('name="empresa"');
  expect(html).toContain('name="rubro"');
  expect(html).toContain("Tu cuenta es gratis para siempre.");
  expect(html).not.toMatch(/\d+ días/);
  expect(html).not.toMatch(/prueba/i);
});

test("con un plan elegido en la portada avisa que lo deja pedido, sin días de prueba", () => {
  const html = renderToStaticMarkup(vista("Premium"));
  expect(html).toContain("te dejamos pedido el plan Premium");
  expect(html).toContain("gratis para siempre");
  expect(html).not.toMatch(/\d+ días/);
});
