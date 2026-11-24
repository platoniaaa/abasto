import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";

const plan = vi.hoisted(() => ({ codigo: "prueba" }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));
vi.mock("next/headers", () => ({ cookies: async () => new Map() }));
vi.mock("../../lib/auth/sesion", () => ({ sesionActual: async () => ({ nombre: "Ana", esSuperAdmin: false, empresaActivaId: "e1", segundaClave: true }) }));
vi.mock("../../lib/api", () => ({
  COOKIE_ACCESO_SOPORTE: "x",
  llamarApi: async (ruta: string) =>
    ruta === "/api/v1/sesion" ? { ok: true, datos: { empresa_activa: { id: "e1", nombre_fantasia: "Los Aromos", rol: "comprador", plan_codigo: plan.codigo } } } : { ok: false, estado: 404, error: { codigo: "X", mensaje: "x" } },
}));
vi.mock("./MarcoFlujo", () => ({ TRAZO_PLAN: "", TRAZO_TRASLADOS: "", MarcoFlujo: ({ detalle }: { detalle: string }) => <p>{detalle}</p> }));
vi.mock("./soporte", () => ({ salirDeSoporte: vi.fn() }));

import LayoutFlujo from "./layout";

it.each([
  ["prueba", "Ana · Comprador · Prueba gratis"],
  ["pago", "Ana · Comprador · Plan Premium"],
])("el encabezado con el plan %s dice «%s»", async (codigo, detalle) => {
  plan.codigo = codigo;
  expect(renderToStaticMarkup(await LayoutFlujo({ children: null }))).toContain(detalle);
});
