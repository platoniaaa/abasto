// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Bienvenida } from "./Bienvenida";
import type { EstadoBienvenida } from "./estado";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const accion = vi.fn<(previo: EstadoBienvenida, datos: FormData) => Promise<EstadoBienvenida>>();
let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  accion.mockReset();
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
  act(() => raiz.render(<Bienvenida empresa="Los Aromos" dolor="" accion={accion} />));
});
afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
});

const opcion = (valor: string) => contenedor.querySelector<HTMLInputElement>(`input[name=dolor][value=${valor}]`)!;
const ir = () => act(async () => contenedor.querySelector("form")!.requestSubmit());

test("Abastín confirma la empresa y hace una sola pregunta, en palabras del dueño", () => {
  expect(contenedor.textContent).toContain("Listo, Los Aromos ya está creada.");
  expect(contenedor.querySelector("h1")!.textContent).toBe("¿Qué te duele más: quedarte sin stock o tener plata parada?");
  expect(contenedor.querySelectorAll("fieldset")).toHaveLength(1);
  const textos = [...contenedor.querySelectorAll("label")].map((l) => l.querySelector(".bienvenida__texto")!.textContent);
  expect(textos).toEqual(["Quedarme sin stock", "Tener plata parada", "No lo sé todavía"]);
  expect(contenedor.textContent).not.toMatch(/nivel de servicio|%/);
  expect([...contenedor.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Ir a mi Inicio"]);
  expect(contenedor.querySelector('a[href="/configuracion#afinar"]')).toBeTruthy();
});

test("«Ir a mi Inicio» manda lo elegido", async () => {
  accion.mockResolvedValue({ error: null, dolor: "quiebres" });
  act(() => opcion("quiebres").click());
  await ir();
  expect(accion.mock.calls[0]![1].get("dolor")).toBe("quiebres");
});

test("se puede seguir sin responder", async () => {
  accion.mockResolvedValue({ error: null, dolor: "" });
  await ir();
  expect(accion).toHaveBeenCalledTimes(1);
  expect(accion.mock.calls[0]![1].get("dolor")).toBeNull();
});

test("si no pudo guardar, lo dice con el foco en el aviso y conserva lo elegido", async () => {
  accion.mockResolvedValue({ error: "No pude guardar tu respuesta.", dolor: "sobrestock" });
  act(() => opcion("sobrestock").click());
  await ir();
  const aviso = contenedor.querySelector("[role=alert]")!;
  expect(aviso.textContent).toBe("No pude guardar tu respuesta.");
  expect(document.activeElement).toBe(aviso);
  expect(opcion("sobrestock").checked).toBe(true);
});

test("sin el nombre de la empresa igual confirma, y marca lo que ya había respondido", () => {
  const html = renderToStaticMarkup(<Bienvenida empresa={null} dolor="sobrestock" accion={accion} />);
  expect(html).toContain("Listo, tu empresa ya está creada.");
  expect(html).toMatch(/name="dolor" checked="" value="sobrestock"/);
});
