import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const permiso = { editar: true };
vi.mock("../../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../../lib/rol", () => ({ puedo: async () => permiso.editar, planIncluye: async () => false }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));

import { crearProveedor } from "../acciones";
import NuevoProveedor from "./page";

describe("/proveedores/nuevo", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    permiso.editar = true;
  });

  it("trae los campos de la planilla y de la ficha, con el costo de pedir; sin portal en Gratis", async () => {
    const html = renderToStaticMarkup(await NuevoProveedor());
    for (const campo of ["codigo", "nombre", "plazo_declarado_dias_corridos", "canal_pedido", "correo_pedidos", "whatsapp_pedidos", "portal_url", "dias_pedido", "cada_dias_habiles", "dias_despacho", "forma_envio", "monto_minimo_clp", "moq_defecto", "multiplo_defecto", "es_importado", "costo_pedir_clp", "contacto_nombre", "contacto_telefono"]) {
      expect(html).toContain(`name="${campo}"`);
    }
    expect(html).toContain("Portal B2B (no disponible: planes Premium y Corporativo)");
    expect(html).toContain("Lo que te cuesta cada pedido");
  });

  it("solo el Administrador lo crea", async () => {
    permiso.editar = false;
    const html = renderToStaticMarkup(await NuevoProveedor());
    expect(html).toContain("Solo un Administrador puede crear proveedores.");
    expect(html).not.toContain('name="codigo"');
  });

  it("manda el código con la ficha y, si algo está mal, vuelve con lo escrito", async () => {
    llamarApi.mockResolvedValue({ ok: false, error: { mensaje: "Revisa los datos.", campos: [{ campo: "plazo_declarado_dias_corridos", mensaje: "Falta este dato." }] } });
    const datos = new FormData();
    datos.set("clave", "k1");
    datos.set("codigo", " pv2 ");
    datos.set("nombre", "Proveedor Dos");
    datos.set("costo_pedir_clp", "12.000");
    const estado = await crearProveedor({ error: null, valores: null, clave: "k1" }, datos);
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/proveedores", {
      metodo: "POST",
      cuerpo: expect.objectContaining({ codigo: "pv2", nombre: "Proveedor Dos", costo_pedir_clp: 12000 }),
      idempotencia: "k1",
    });
    expect(estado.error).toBe("Plazo de entrega: Falta este dato.");
    expect(estado.valores?.nombre).toEqual(["Proveedor Dos"]);
    expect(estado.clave).not.toBe("k1");
  });
});
