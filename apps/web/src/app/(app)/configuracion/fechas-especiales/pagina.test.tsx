import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const puedo = vi.fn(async () => true);
vi.mock("../../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../../lib/rol", () => ({ puedo: () => puedo() }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));

import FechasEspeciales from "./page";

const CHILE = [
  { nombre: "Semana Santa", mes: 3, movil: "semana_santa" },
  { nombre: "Fiestas Patrias", mes: 9, movil: null },
  { nombre: "Navidad y Año Nuevo", mes: 12, movil: null },
];

async function pagina(datos: Record<string, unknown>): Promise<string> {
  llamarApi.mockImplementation(async () => ({ ok: true, datos: { fechas: CHILE, es_de_chile: true, chile: CHILE, revision: 3, ...datos } }));
  return renderToStaticMarkup(await FechasEspeciales({ searchParams: Promise.resolve({}) }));
}

describe("/configuracion/fechas-especiales", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    puedo.mockImplementation(async () => true);
  });

  it("el Administrador edita el calendario de Chile con filas para agregar", async () => {
    const html = await pagina({});
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/fechas-especiales");
    expect(html).toContain("Calendario de Chile");
    expect(html).toContain('value="Fiestas Patrias"');
    expect(html).toContain("Guardar calendario");
    expect(html.match(/placeholder="Nueva fecha"/g)).toHaveLength(3);
    expect(html).not.toContain("Volver al de Chile");
  });

  it("Semana Santa cambia de mes según el año y la pantalla dice qué cambia de verdad", async () => {
    const html = await pagina({});
    expect(html).toContain("marzo o abril, según el año (la próxima: marzo)");
    expect(html).toContain('name="movil" value="semana_santa"');
    expect(html.match(/name="movil" value=""/g)).toHaveLength(5); // las otras 2 fechas y las 3 filas nuevas
    expect(html).toContain("Si cambias el mes de una fecha, esos productos lo siguen desde el próximo cálculo");
    expect(html).toContain("los marcados por mes no cambian");
  });

  it("con un calendario propio ofrece volver al de Chile", async () => {
    const html = await pagina({ fechas: [{ nombre: "Aniversario de la comuna", mes: 11 }], es_de_chile: false });
    expect(html).toContain("Tu calendario");
    expect(html).toContain('value="Aniversario de la comuna"');
    expect(html).toContain("Volver al de Chile");
  });

  it("sin permiso de editar solo muestra las fechas", async () => {
    puedo.mockImplementation(async () => false);
    const html = await pagina({});
    expect(html).toContain("Solo un Administrador puede cambiar el calendario.");
    expect(html).toContain("septiembre");
    expect(html).not.toContain("Guardar calendario");
    expect(html).not.toContain("<input");
  });
});
