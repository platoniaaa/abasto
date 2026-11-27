import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const permiso = { editar: true };
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../lib/rol", () => ({ puedo: async () => permiso.editar }));
vi.mock("../PanelAbastin", () => ({ abrirAbastin: vi.fn() }));

import Proveedores from "./page";

const PROVEEDOR = {
  id: "p1",
  codigo: "PV1",
  nombre: "Proveedor Uno",
  plazo_dias: 9,
  correo_pedidos: null,
  canal_pedido: "correo",
  whatsapp_pedidos: null,
  portal_url: null,
  portal_disponible: false,
  completo_pct: 73,
  n_faltantes: 2,
  costo_pedir_clp: null,
  en_plan: true,
};

async function pagina(): Promise<string> {
  llamarApi.mockImplementation(async () => ({ ok: true, datos: [PROVEEDOR] }));
  return renderToStaticMarkup(await Proveedores({ searchParams: Promise.resolve({}) }));
}

describe("/proveedores", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    permiso.editar = true;
  });

  it("quien puede editar ve «Completar con Abastín»", async () => {
    const html = await pagina();
    expect(html).toContain("Proveedor Uno");
    expect(html).toContain("Completar con Abastín");
    expect(html).toContain('href="/proveedores/nuevo"');
  });

  it("quien solo ve la lista no tiene el botón de Abastín", async () => {
    permiso.editar = false;
    const html = await pagina();
    expect(html).toContain("Ver ficha");
    expect(html).not.toContain("Completar con Abastín");
    expect(html).not.toContain("Nuevo proveedor");
  });
});
