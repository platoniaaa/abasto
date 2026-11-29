import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a) }));
vi.mock("./acciones", () => ({ empezar: vi.fn() }));
vi.mock("next/headers", () => ({ headers: async () => new Headers() }));
const capturar = vi.hoisted(() => vi.fn());
vi.mock("@sentry/nextjs", () => ({ captureException: capturar }));

import PaginaArranque, { metadata } from "./page";

const pagina = async () => renderToStaticMarkup(await PaginaArranque({ searchParams: Promise.resolve({}) }));

beforeEach(() => {
  capturar.mockReset();
  llamarApi.mockReset().mockImplementation(async (ruta: string) =>
    ruta === "/api/v1/empresa"
      ? { ok: true, datos: { nombre_fantasia: "Los Aromos", rubro: "ferreteria" } }
      : { ok: true, datos: { estado: "en_curso", respuestas: { OB15: { nivel_servicio: "0.98" } } } },
  );
});

it("es el último paso del alta, con el nombre de la empresa y una sola pregunta (no las 15 de antes)", async () => {
  const html = await pagina();
  expect(metadata.title).toBe("Bienvenida");
  expect(html).toContain('class="marco-alta"');
  expect(html).toMatch(/aria-current="step".*Listo/);
  expect(html).toContain("Listo, Los Aromos ya está creada.");
  expect(html).not.toContain("Pregunta 1 de");
  expect(html.match(/<fieldset/g)).toHaveLength(1);
  expect(html).toMatch(/name="dolor" checked="" value="quiebres"/); // lo que ya había respondido
});

it("si la API no responde, la pantalla sale igual y avisa al monitoreo", async () => {
  llamarApi.mockRejectedValue(new TypeError("fetch failed"));
  const html = await pagina();
  expect(html).toContain("Listo, tu empresa ya está creada.");
  expect(html).toContain("Ir a mi Inicio");
  expect(capturar).toHaveBeenCalledTimes(2);
});


it("si la empresa quedó sin rubro (el alta no alcanzó a guardarlo), lo pregunta antes de «Ir a mi Inicio»", async () => {
  llamarApi.mockImplementation(async (ruta: string) =>
    ruta === "/api/v1/empresa" ? { ok: true, datos: { nombre_fantasia: "Los Aromos", rubro: null } } : { ok: true, datos: { estado: "en_curso", respuestas: {} } },
  );
  const html = await pagina();
  expect(html).toContain("¿A qué se dedica tu empresa?");
  expect(html).toContain('name="pedir_rubro"');
  expect(html.match(/name="rubro"/g)).toHaveLength(4);
  expect(html.match(/<fieldset/g)).toHaveLength(2);
});

it("con el rubro ya guardado no lo vuelve a preguntar", async () => {
  llamarApi.mockImplementation(async (ruta: string) =>
    ruta === "/api/v1/empresa" ? { ok: true, datos: { nombre_fantasia: "Los Aromos", rubro: "ferreteria" } } : { ok: true, datos: { estado: "en_curso", respuestas: {} } },
  );
  expect(await pagina()).not.toContain('name="rubro"');
});
