import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../lib/auth/sesion", () => ({ sesionActual: async () => null }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));

import PlanYSoporte from "./page";

const PLAN = {
  plan_codigo: "pago",
  codigo_asignado: "pago",
  por_integracion: false,
  limites: {},
  uso: null,
  solicitud_abierta: null,
  puede_pedir_pago: false,
  prueba_vence_en: null,
  prueba_vencida: false,
  planes_elegibles: [],
  precios: null,
  enlace_agenda: null,
  transferencia_pendiente: null,
  transferencia_datos: null,
  transferencia_monto: null,
  transferencia_referencia: null,
  transferencia_comprobante: null,
};

async function pagina(plan: object): Promise<string> {
  llamarApi.mockImplementation(async (ruta: string) => ({ ok: true, datos: ruta.endsWith("/plan") ? { ...PLAN, ...plan } : [] }));
  return renderToStaticMarkup(await PlanYSoporte({ searchParams: Promise.resolve({}) }));
}

describe("/plan con una transferencia por confirmar", () => {
  beforeEach(() => {
    llamarApi.mockReset();
  });

  it("muestra el plan activado, el monto, la referencia, los datos y a dónde mandar el comprobante", async () => {
    const html = await pagina({
      codigo_asignado: "pago",
      transferencia_pendiente: { id: "s1", plan_codigo: "corporativo", periodicidad: "anual", transferencia_confirmar_antes_de: "2026-12-01T12:00:00Z" },
      transferencia_monto: "$3.600.000 + IVA al año",
      transferencia_referencia: "AB-1234ABCD",
      transferencia_datos: "Banco: Banco de Prueba\nCuenta: 000123",
      transferencia_comprobante: "contacto@abasto.test",
    });
    for (const texto of ["Activamos tu plan Corporativo", "$3.600.000 + IVA al año", "AB-1234ABCD", "Banco: Banco de Prueba\nCuenta: 000123", "contacto@abasto.test"]) {
      expect(html).toContain(texto);
    }
  });

  it("sin transferencia pendiente no muestra nada por pagar", async () => {
    const html = await pagina({});
    for (const texto of ["Activamos tu plan", "Monto:", "comprobante"]) expect(html).not.toContain(texto);
  });
});
