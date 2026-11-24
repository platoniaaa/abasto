// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { expect, test, vi } from "vitest";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("./acciones", () => ({ confirmar: vi.fn(), terminar: vi.fn() }));
vi.mock("../abastin/ConectarWhatsapp", () => ({ ConectarWhatsapp: () => null }));

import { Conversacion } from "./Conversacion";

test("OB01 con el nombre conocido: lo trae escrito y no lo vuelve a preguntar", () => {
  const html = renderToStaticMarkup(<Conversacion respuestas={{}} empresa="Los Aromos" />);
  expect(html).toContain("El nombre ya lo tengo");
  expect(html).toContain('value="Los Aromos"');
});

test("OB01 sin el nombre: no dice que ya lo tiene", () => {
  const html = renderToStaticMarkup(<Conversacion respuestas={{}} empresa={null} />);
  expect(html).not.toContain("El nombre ya lo tengo");
  expect(html).toContain("¿cómo se llama tu empresa, cuál es su RUT y a qué se dedica?");
  expect(html).toContain("para dejar tu empresa lista");
});

test("OB01 ya respondida se muestra con la misma redacción", () => {
  const respuestas = { OB01: { nombre_fantasia: "Los Aromos" } };
  expect(renderToStaticMarkup(<Conversacion respuestas={respuestas} empresa={null} />)).not.toContain("El nombre ya lo tengo");
});
