import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../../lib/rol", () => ({ puedo: async () => true }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));

import type { Ficha, Frecuencia } from "../ficha";
import FichaProveedor from "./page";

const FR: Frecuencia = {
  estado: "ok",
  revision_optima_dias_habiles: 20,
  revision_libro_dias_habiles: 20.41,
  revision_actual_dias_habiles: 5,
  pedidos_al_anio_optimo: 12.5,
  costo_anual_actual_clp: 530000,
  costo_anual_optimo_clp: 245000,
  ahorro_anual_clp: 285000,
  valor_anual_clp: 12000000,
  costo_pedir_clp: 10000,
  ciclo_minimo_dias_habiles: null,
  formula: "R* = √(2·K / (h·V)) × H;  C(R) = K·H/R + h·V·R/(2·H)",
  formula_con_numeros: "R* = √(2·$10.000 / (0,25·$12.000.000)) × 250 = 20,4 días hábiles",
  vida_util_limita: false,
  provisional: false,
  aviso: "Desde tu próximo cálculo, las sugerencias usarán esta frecuencia.",
};

const FICHA: Ficha = {
  id: "p1",
  revision: 3,
  codigo: "PV1",
  nombre: "Proveedor Uno",
  contacto_nombre: null,
  contacto_telefono: null,
  correo_pedidos: null,
  canal_pedido: "correo",
  whatsapp_pedidos: null,
  portal_url: null,
  portal_disponible: false,
  plazo_declarado_dias_corridos: 9,
  dias_pedido: [1, 4],
  dias_despacho: null,
  cada_dias_habiles: null,
  monto_minimo_clp: 0,
  moq_defecto: 1,
  multiplo_defecto: 1,
  forma_envio: null,
  costo_pedir_clp: 10000,
  es_importado: false,
  faltantes: [
    { campo: "canal", importancia: "necesario", texto: "Por dónde le pides: falta el correo de pedidos." },
    { campo: "contacto", importancia: "util", texto: "Con quién hablas allá y a qué número." },
  ],
  completo_pct: 73,
  en_plan: true,
  aviso_plan: null,
  frecuencia: FR,
  productos: [{ producto_id: "a1", revision: 1, codigo: "A1", nombre: "Producto A", moq: null, multiplo: null, es_principal: true }],
  ayuda_costo_pedir: "Lo que te cuesta cada pedido: el flete, o lo que gastas en ir a buscarlo (bencina, tiempo, peajes).",
  aviso: null,
};

async function pagina(ficha: Partial<Ficha>): Promise<string> {
  llamarApi.mockImplementation(async () => ({ ok: true, datos: { ...FICHA, ...ficha } }));
  return renderToStaticMarkup(await FichaProveedor({ params: Promise.resolve({ id: "p1" }), searchParams: Promise.resolve({}) }));
}

describe("/proveedores/[id]", () => {
  beforeEach(() => llamarApi.mockReset());

  it("muestra lo que falta, las secciones y el botón de Abasto", async () => {
    const html = await pagina({});
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/proveedores/p1/ficha");
    for (const texto of ["Proveedor Uno", "Faltan 2 datos", "Ficha al 73%", "Lo que falta", "Por dónde le pides: falta el correo de pedidos.", "Contacto", "Pedidos y despacho", "Condiciones", "Costo de pedir", "Productos que provee", "Completar con Abasto"]) {
      expect(html).toContain(texto);
    }
    expect(html).toContain("Lo que te cuesta cada pedido");
    // El nombre se cambia aquí; el código, no.
    expect(html).toContain('name="nombre"');
    expect(html).toContain("El código PV1 no se cambia");
  });

  it("con costo de pedir: cada cuánto conviene, el botón y el ¿Por qué? con la fórmula del motor", async () => {
    const html = await pagina({});
    expect(html).toContain("Cada cuánto conviene pedir");
    expect(html).toContain("Hoy pides cada 5 días hábiles.");
    expect(html).toContain("conviene cada 20. Ahorrarías unos");
    expect(html).toContain("Usar esta frecuencia");
    expect(html).toContain("¿Por qué?");
    expect(html).toContain("R* = √(2·$10.000 / (0,25·$12.000.000)) × 250 = 20,4 días hábiles");
    expect(html).toContain("Desde tu próximo cálculo, las sugerencias usarán esta frecuencia.");
  });

  it("sin costo de pedir: lo pide y no ofrece frecuencia", async () => {
    const html = await pagina({ costo_pedir_clp: null, frecuencia: { ...FR, estado: "falta_costo_pedir", revision_optima_dias_habiles: null, ahorro_anual_clp: null } });
    expect(html).toContain("Pon tu costo de pedir y te digo cada cuánto conviene pedir.");
    expect(html).not.toContain("Usar esta frecuencia");
  });

  it("si los días de pedido no alcanzan para la vida útil, lo avisa", async () => {
    const html = await pagina({ frecuencia: { ...FR, vida_util_limita: true } });
    expect(html).toContain("no alcanzas a pedir antes de la mitad de la vida útil");
    expect(await pagina({})).not.toContain("no alcanzas a pedir");
  });

  it("empresa nueva sin corrida del motor ni costo de pedir: igual pide el costo de pedir", async () => {
    const html = await pagina({ costo_pedir_clp: null, frecuencia: null });
    expect(html).toContain("Pon tu costo de pedir y te digo cada cuánto conviene pedir.");
    expect(html).not.toContain("Usar esta frecuencia");
    expect(html).not.toContain("¿Por qué?");
  });

  it("los números de los campos van a la chilena, para que guardar sin tocarlos no los multiplique por 1.000", async () => {
    const html = await pagina({
      monto_minimo_clp: 1260.504,
      moq_defecto: 0.125,
      multiplo_defecto: 1000,
      costo_pedir_clp: 15000.5,
      cada_dias_habiles: 2.5,
      productos: [{ producto_id: "a1", revision: 1, codigo: "A1", nombre: "Producto A", moq: 1260.504, multiplo: 0.125, es_principal: true }],
    });
    for (const [nombre, valor] of [["monto_minimo_clp", "1260,504"], ["moq_defecto", "0,125"], ["multiplo_defecto", "1000"], ["costo_pedir_clp", "15000,5"], ["cada_dias_habiles", "2,5"], ["moq", "1260,504"], ["multiplo", "0,125"]]) {
      expect(html).toMatch(new RegExp(`name="${nombre}"[^>]*value="${valor}"`));
    }
  });

  it("fuera del plan gratis: avisa y no muestra la frecuencia ni la ayuda de Abasto", async () => {
    const aviso = "Tu plan gratis optimiza 10 proveedores. Los demás se guardan y siguen en tus sugerencias.";
    const html = await pagina({ en_plan: false, aviso_plan: aviso, frecuencia: null });
    expect(html).toContain(aviso);
    expect(html).not.toContain("Cada cuánto conviene pedir");
    expect(html).not.toContain("Completar con Abasto");
    expect(html).toContain("Guardar cambios");
  });
});
