import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../acciones", () => ({ guardarPrecios: vi.fn(), guardarTopeIa: vi.fn() }));

import PreciosPanel from "./page";

async function pagina(cuenta: object): Promise<string> {
  const precios = { precios: { planes: {} }, transferencia_plazo_confirmacion_dias: 5, enlace_agenda: null, revision: 1, ...cuenta };
  llamarApi.mockImplementation(async (ruta: string) => ({ ok: true, datos: ruta.endsWith("/precios") ? precios : [] }));
  return renderToStaticMarkup(await PreciosPanel({ searchParams: Promise.resolve({}) }));
}

describe("la cuenta para transferencias en /plataforma/precios", () => {
  it("se edita por campo", async () => {
    const html = await pagina({ transferencia_datos: "Banco: Uno", transferencia_cuenta: { banco: "Banco Uno", numero: "000123", rut: "76123451-K" } });
    for (const texto of ['name="cuenta_banco"', 'value="Banco Uno"', 'name="cuenta_numero"', 'value="000123"', 'value="76123451-K"', 'name="cuenta_tipo_cuenta"', 'name="cuenta_titular"', 'name="cuenta_correo"']) {
      expect(html).toContain(texto);
    }
    expect(html).not.toContain("Cárgala por campo");
  });

  it("lo que no cabe en un campo queda a la vista en «Otros datos»", async () => {
    const html = await pagina({ transferencia_datos: "x", transferencia_cuenta: { banco: "Uno", numero: "123", otros: "Avisa al transferir" } });
    expect(html).toMatch(/<textarea[^>]*name="cuenta_otros"[^>]*>Avisa al transferir<\/textarea>/);
  });

  it("un texto de antes que no alcanza queda a la vista y pide cargarla por campo", async () => {
    const html = await pagina({ transferencia_datos: "Banco de antes, cuenta 1", transferencia_cuenta: null });
    expect(html).toContain("Cárgala por campo");
    expect(html).toMatch(/<textarea[^>]*name="cuenta_otros"[^>]*>Banco de antes, cuenta 1<\/textarea>/);
  });
});
