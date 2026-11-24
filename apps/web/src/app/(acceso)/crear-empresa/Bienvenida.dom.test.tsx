// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Bienvenida } from "./Bienvenida";
import type { EstadoRegistro } from "./estado";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const accion = vi.fn<(previo: EstadoRegistro, datos: FormData) => Promise<EstadoRegistro>>();
const vista = (dias: number | null = 30) => <Bienvenida nombre="Ana" correo="ana@ejemplo.cl" diasPrueba={dias} clave="clave-1" accion={accion} />;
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

const registro = () => contenedor.querySelector("[role=log]")!.textContent ?? "";
const boton = (texto: string) => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === texto)!;
const apretar = (texto: string) => act(async () => boton(texto).click());
async function nombrar(nombre: string) {
  const campo = contenedor.querySelector<HTMLInputElement>("#nombre-empresa")!;
  campo.value = nombre;
  await act(async () => campo.form!.requestSubmit());
}

test("el guion llega a la confirmación sin crear nada y «Sí, créala» manda el nombre y la clave", async () => {
  expect(registro()).toContain("¡Hola, Ana! Soy Abastín, tu comprador digital. ¿Cómo quieres partir?");
  expect(contenedor.textContent).not.toContain("Ver un ejemplo");
  await apretar("Registrar mi empresa");
  expect(registro()).toContain("¡Perfecto! ¿Cómo se llama tu empresa?");
  expect(document.activeElement?.id).toBe("nombre-empresa");
  await nombrar("  Los Aromos  ");
  expect(registro()).toContain("¿La creo como Los Aromos? Tienes 30 días gratis, sin tarjeta.");
  expect(document.activeElement?.getAttribute("role")).toBe("group"); // un Enter de más no la crea
  expect(accion).not.toHaveBeenCalled();
  accion.mockResolvedValue({ error: null, empresa: "Los Aromos", desde: "chat", clave: "clave-1" });
  await apretar("Sí, créala");
  const datos = accion.mock.calls[0]![1];
  expect([datos.get("empresa"), datos.get("clave"), datos.get("desde")]).toEqual(["Los Aromos", "clave-1", "chat"]);
});

test("un nombre fuera de 2 a 80 caracteres no avanza, y corregir conserva lo escrito", async () => {
  await apretar("Registrar mi empresa");
  await nombrar(" a ");
  expect(contenedor.querySelector("#nombre-empresa-error")?.textContent).toContain("2 a 80");
  await nombrar("Los Aromas");
  await apretar("Corregir");
  await nombrar("Los Aromas");
  expect(contenedor.querySelector<HTMLInputElement>("[role=group] input[name=intento]")!.value).toBe("1"); // corregir es otro intento
  await apretar("Corregir");
  expect(contenedor.querySelector<HTMLInputElement>("#nombre-empresa")!.value).toBe("Los Aromas");
  expect(accion).not.toHaveBeenCalled();
});

test("un error de la API se ve en la conversación, conserva el nombre y el reintento lleva la clave nueva", async () => {
  accion.mockResolvedValue({ error: "Ese nombre no se puede usar.", empresa: "Los Aromos", desde: "chat", clave: "clave-2" });
  await apretar("Registrar mi empresa");
  await nombrar("Los Aromos");
  await apretar("Sí, créala");
  expect(registro()).toContain("Ese nombre no se puede usar.");
  await apretar("Sí, créala");
  const datos = accion.mock.calls[1]![1];
  expect([datos.get("empresa"), datos.get("clave")]).toEqual(["Los Aromos", "clave-2"]);
});

test("un error del formulario se ve en el formulario, abierto y con lo escrito", async () => {
  accion.mockResolvedValue({ error: "Ese nombre no se puede usar.", empresa: "Los Aromos", desde: "formulario", clave: "clave-2" });
  const campo = contenedor.querySelector<HTMLInputElement>("#empresa")!;
  campo.value = "Los Aromos";
  await act(async () => campo.form!.requestSubmit());
  expect(contenedor.querySelector("details")!.open).toBe(true);
  expect(contenedor.querySelector("details [role=alert]")?.textContent).toBe("Ese nombre no se puede usar.");
  expect(campo.value).toBe("Los Aromos");
});

test("el título y el grupo de respuestas se entienden sin ver la pantalla", async () => {
  expect(contenedor.querySelector("h1")!.textContent).toBe("Abastín: registra tu empresa");
  const grupo = () => contenedor.querySelector("[role=group]")!.getAttribute("aria-label");
  expect(grupo()).toBe("¿Cómo quieres partir?");
  await apretar("Me invitaron");
  expect(grupo()).toBe("Te invitaron");
  await apretar("Volver");
  await apretar("Registrar mi empresa");
  await nombrar("Los Aromos");
  expect(grupo()).toBe("¿La creo como Los Aromos?");
});

test("«Me invitaron» explica cómo seguir y deja volver", async () => {
  await apretar("Me invitaron");
  expect(registro()).toContain("abre el enlace que viene en el correo");
  expect(registro()).toContain("ana@ejemplo.cl");
  await apretar("Volver");
  expect(boton("Registrar mi empresa")).toBeTruthy();
});

test("sin JavaScript queda el formulario, y sin los días de la API no se inventa un número", () => {
  const html = renderToStaticMarkup(vista(null));
  expect(html).toMatch(/<summary>Prefiero un formulario<\/summary><form/);
  expect(html).toContain("Partes con una prueba gratis, sin tarjeta.");
  expect(html).not.toMatch(/\d+ días/);
});
