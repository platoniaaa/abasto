import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, test, vi } from "vitest";

const llamarApi = vi.fn();
const dejarAviso = vi.fn();
const redirect = vi.fn((ruta: string) => {
  throw new Error(`redirect:${ruta}`);
});
vi.mock("next/navigation", () => ({ redirect: (ruta: string) => redirect(ruta) }));
vi.mock("../../../lib/api", () => ({ llamarApi: (...a: unknown[]) => llamarApi(...a) }));
vi.mock("../../../lib/aviso_pagina", () => ({ dejarAviso: (...a: unknown[]) => dejarAviso(...a) }));

import { descartarCarga } from "./acciones";
import { SinTerminar } from "./SinTerminar";

const ID = "0b9e1c3a-2f4d-4e6a-8b1c-3d5e7f9a1b2c";

beforeEach(() => {
  llamarApi.mockReset();
  dejarAviso.mockReset();
  redirect.mockClear();
});

test("sin cargas abiertas no muestra nada", () => {
  expect(renderToStaticMarkup(<SinTerminar cargas={[]} />)).toBe("");
});

test("lista cada archivo sin terminar con su botón Descartar", () => {
  const html = renderToStaticMarkup(
    <SinTerminar cargas={[{ id: ID, tipo: "ventas", nombre_archivo: "ventas_marzo.xlsx", tamano_bytes: 60 * 1024 * 1024, estado: "lista", actualizado_en: "2026-12-12T10:00:00Z" }]} />,
  );
  expect(html).toContain("Archivos sin terminar");
  expect(html).toContain("ventas_marzo.xlsx");
  expect(html).toContain("60 MB");
  expect(html).toContain("revisado, sin guardar");
  expect(html).toContain("cambió el 12-12-2026 a las 07:00"); // cuarta vuelta (T52): la hora de Santiago
  expect(html).toContain(`value="${ID}"`);
  expect(html.match(/<button/g)).toHaveLength(1);
});

test("descartar llama a la API y deja el aviso en la cookie de /datos, no en la URL", async () => {
  llamarApi.mockResolvedValue({ ok: true, datos: null });
  const datos = new FormData();
  datos.set("id", ID);
  datos.set("nombre", "ventas_marzo.xlsx");
  await expect(descartarCarga(datos)).rejects.toThrow("redirect:/datos");
  expect(llamarApi).toHaveBeenCalledWith(`/api/v1/cargas/previas/${ID}/descartar`, { metodo: "POST" });
  expect(dejarAviso).toHaveBeenCalledWith("/datos", { ok: "Descarté «ventas_marzo.xlsx»: ya no ocupa espacio." });
});

test("un id que no es de una carga no llega a la API", async () => {
  const datos = new FormData();
  datos.set("id", "../../usuarios/yo");
  await expect(descartarCarga(datos)).rejects.toThrow("redirect:/datos");
  expect(llamarApi).not.toHaveBeenCalled();
  expect(dejarAviso).toHaveBeenCalledWith("/datos", { error: "No encontramos ese archivo. Recarga la página." });
});
