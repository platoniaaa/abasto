import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";

const plan = vi.hoisted(() => ({ codigo: "gratis", cupos: [] as unknown[] }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));
vi.mock("next/headers", () => ({ cookies: async () => new Map() }));
vi.mock("../../lib/auth/sesion", () => ({ sesionActual: async () => ({ nombre: "Ana", esSuperAdmin: false, empresaActivaId: "e1", segundaClave: true }) }));
vi.mock("../../lib/api", () => ({
  COOKIE_ACCESO_SOPORTE: "x",
  llamarApi: async (ruta: string) =>
    ruta === "/api/v1/sesion" ? { ok: true, datos: { empresa_activa: { id: "e1", nombre_fantasia: "Los Aromos", rol: "comprador", plan_codigo: plan.codigo, cupos: plan.cupos } } } : { ok: false, estado: 404, error: { codigo: "X", mensaje: "x" } },
}));
vi.mock("./MarcoFlujo", () => ({
  MarcoFlujo: ({ persona, cargo, insignia, aviso }: { persona: string; cargo: string; insignia: string; aviso: ReactNode }) => (
    <>
      <p data-persona={persona} data-cargo={cargo} data-insignia={insignia} />
      {aviso}
    </>
  ),
}));
vi.mock("./soporte", () => ({ salirDeSoporte: vi.fn() }));
vi.mock("../../componentes/ejemplo/FranjaEjemplo", () => ({ FranjaEjemplo: () => null }));

import LayoutFlujo from "./layout";

// El armazón recibe por separado quién es, su rol y la insignia del plan: los presenta sin unirlos con puntos medios.
it.each([
  ["gratis", "Gratis para siempre"],
  ["prueba", "Gratis para siempre"],
  ["pago", "Plan Premium"],
])("el encabezado con el plan %s presenta a Ana como Comprador y su insignia dice «%s»", async (codigo, insignia) => {
  plan.codigo = codigo;
  plan.cupos = [];
  const html = renderToStaticMarkup(await LayoutFlujo({ children: null }));
  expect(html).toContain(`<p data-persona="Ana" data-cargo="Comprador" data-insignia="${insignia}"></p>`);
  expect(html).not.toMatch(/prueba/i);
});

it("el aviso de límite aparece solo con un cupo que deja algo en pausa, con el texto de la API; nunca por el historial ni la sucursal", async () => {
  plan.codigo = "gratis";
  const cupo = (clave: string, alcanzado: boolean, texto: string | null) => ({ clave, limite: 4, usado: 4, alcanzado, texto });
  plan.cupos = [
    cupo("historial_meses", true, "Ves los últimos 3 meses."),
    cupo("limite_sucursales", true, "Ya tienes todas las sucursales de tu plan."),
    cupo("limite_proveedores", false, null),
  ];
  expect(renderToStaticMarkup(await LayoutFlujo({ children: null }))).not.toContain('role="status"');
  plan.cupos = [cupo("limite_cargas_mes", true, "Ya usaste tus 4 cargas de este mes.")];
  const html = renderToStaticMarkup(await LayoutFlujo({ children: null }));
  expect(html).toContain("Ya usaste tus 4 cargas de este mes.");
  expect(html).not.toContain("Ver planes"); // el Comprador no elige plan
});
