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

describe("/plan con Gratis para siempre", () => {
  beforeEach(() => {
    llamarApi.mockReset();
  });

  it("muestra los siete límites con su uso, el texto del que se alcanzó y lo que agrega Premium, sin prueba", async () => {
    const cupo = (clave: string, limite: number | null, usado: number, texto: string | null = null) => ({ clave, limite, usado, alcanzado: texto !== null, texto });
    const html = await pagina({
      plan_codigo: "gratis",
      codigo_asignado: "gratis",
      cupos: [
        cupo("limite_sucursales", 1, 1),
        cupo("limite_usuarios", 2, 1),
        cupo("limite_productos", 5000, 120),
        cupo("limite_proveedores", 10, 3),
        cupo("limite_cargas_mes", 4, 4, "Ya usaste tus 4 cargas de este mes."),
        cupo("limite_mensajes_abastin_mes", 100, 12),
        cupo("historial_meses", 3, 2),
      ],
    });
    for (const texto of ["Lo que usas", "Sucursales activas", "1 de 1", "120 de 5.000", "Proveedores", "3 de 10", "4 de 4", "12 de 100", "Meses de historial"]) {
      expect(html).toContain(texto);
    }
    expect(html).toContain("Ya usaste tus 4 cargas de este mes.");
    expect(html).toContain("Lo que agrega Premium");
    expect(html).toContain("Abasto envía tus pedidos al proveedor");
    expect(html).toContain("Tu plan es <strong>Gratis para siempre</strong>: sin tarjeta y sin fecha de término.");
    expect(html).not.toMatch(/tu prueba/i);
  });

  it("si ya tiene más de lo que el plan muestra, dice «Ves 3 de tus 5» y no «5 de 3»", async () => {
    const html = await pagina({ cupos: [{ clave: "historial_meses", limite: 3, usado: 5, alcanzado: true, texto: null }] });
    expect(html).toContain("Ves 3 de tus 5");
    expect(html).not.toContain("5 de 3");
  });

  it("las viñetas de cada plan son las de la portada: Premium deja el archivo para el portal B2B y Corporativo lo carga", async () => {
    const elegible = (codigo: string, nombre: string) => ({
      codigo,
      nombre,
      limite_sucursales: 16,
      limite_usuarios: 30,
      limite_productos: 50000,
      red_multisucursal: true,
      canales_mensajeria: true,
      conectores: true,
    });
    const html = await pagina({ puede_pedir_pago: true, planes_elegibles: [elegible("pago", "Premium"), elegible("corporativo", "Corporativo")] });
    const listas = html.split('class="opcion-plan__lista"').slice(1);
    expect(listas).toHaveLength(2);
    expect(listas[0]).toContain("Abasto envía tus pedidos al proveedor");
    expect(listas[0]).toContain("archivo listo para cargar"); // Premium entrega el archivo
    expect(listas[1]).toContain("Carga en portales B2B"); // Corporativo lo carga, con tu revisión final
  });

  it("en Premium los límites nuevos dicen «sin límite»", async () => {
    const html = await pagina({ cupos: [{ clave: "limite_cargas_mes", limite: null, usado: 9, alcanzado: false, texto: null }] });
    expect(html).toContain("9 (sin límite)");
  });
});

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

  it("con un plan de pago ofrece cancelar sin perder datos; en Gratis no", async () => {
    const pago = await pagina({ puede_cancelar: true });
    expect(pago).toContain("Cancelar el plan");
    expect(pago).toContain("No se borra nada");
    expect(pago).toContain("Entiendo que vuelvo al plan Gratis");
    const gratis = await pagina({ plan_codigo: "gratis", codigo_asignado: "gratis", puede_cancelar: false });
    expect(gratis).not.toContain("Cancelar el plan");
  });

  it("antes de cancelar dice hasta qué día seguiría el plan, o que vuelve a Gratis al instante", async () => {
    const pagado = await pagina({ puede_cancelar: true, si_cancela_hasta: "2026-12-31" });
    expect(pagado).toContain("Si cancelas hoy, tu plan sigue activo hasta el <strong>31-12-2026</strong>");
    expect(pagado).toContain("Entiendo que mi plan termina el 31-12-2026 y vuelvo a Gratis");
    expect(pagado).not.toContain("al instante");
    // Mientras el plan cancelado sigue corriendo no se puede contratar otro: no se promete «cuando quieras».
    expect(pagado).toContain("cuando termine, puedes volver a contratar");
    expect(pagado).not.toContain("volver a contratar cuando quieras");
    const sinPagar = await pagina({ puede_cancelar: true, si_cancela_hasta: null });
    expect(sinPagar).toContain("tu empresa vuelve al plan Gratis al instante");
    expect(sinPagar).toContain("Puedes volver a contratar cuando quieras");
    expect(sinPagar).not.toContain("¿Ya transferiste?");
  });

  it("con la transferencia por confirmar pide escribir antes de cancelar", async () => {
    const html = await pagina({
      puede_cancelar: true,
      si_cancela_hasta: null,
      transferencia_pendiente: { id: "s1", plan_codigo: "pago", periodicidad: "mensual", transferencia_confirmar_antes_de: "2026-12-20T12:00:00Z" },
      transferencia_comprobante: "contacto@abasto.test",
    });
    expect(html).toContain("¿Ya transferiste? Escríbenos a contacto@abasto.test antes de cancelar");
  });

  it("ya cancelado muestra hasta cuándo sigue y deja arrepentirse, sin ofrecer cancelar otra vez", async () => {
    const html = await pagina({ puede_cancelar: false, cancelado_hasta: "2026-12-31" });
    expect(html).toContain("Cancelaste tu plan. Sigue activo hasta el <strong>31-12-2026</strong>");
    expect(html).toContain("Seguir con mi plan");
    expect(html).not.toContain("Cancelar mi plan");
    expect(await pagina({ puede_cancelar: true, cancelado_hasta: null })).not.toContain("Seguir con mi plan");
  });

  it("ya cancelado deja pedir otro plan sin esperar y dice que se descuentan los días", async () => {
    const corporativo = { codigo: "corporativo", nombre: "Corporativo", limite_sucursales: 16, limite_usuarios: 30, limite_productos: 50000, red_multisucursal: true, canales_mensajeria: true, conectores: true };
    const cancelado = { cancelado_hasta: "2026-12-31", puede_pedir_pago: true, planes_elegibles: [corporativo] };
    const html = await pagina(cancelado);
    expect(html).toContain("los días pagados que no uses se descuentan del primer pago");
    expect(html).toMatch(/<input[^>]*value="corporativo"[^>]*checked|<input[^>]*checked[^>]*value="corporativo"/);
    const baja = await pagina({ ...cancelado, codigo_asignado: "corporativo", planes_elegibles: [{ ...corporativo, codigo: "pago", nombre: "Premium" }] });
    expect(baja).toContain("el plan nuevo puede partir desde el día siguiente");
    expect(baja).not.toContain("se descuentan del primer pago");
  });

  it("con el cambio pedido no ofrece seguir con el plan: primero se retira la solicitud", async () => {
    const solicitud_abierta = { id: "s1", estado: "solicitada", plan_codigo: "corporativo", fecha_llamada: null, contacto_correo: "ana@abasto.test", revision: 1 };
    const html = await pagina({ cancelado_hasta: "2026-12-31", solicitud_abierta });
    expect(html).toContain("primero retira esa solicitud");
    expect(html).not.toContain("Seguir con mi plan");
    expect(html).not.toContain("vuelve al plan Gratis");
  });

  it("si el plan nuevo no está pagado, cancelar devuelve al que tenía pagado", async () => {
    const html = await pagina({ plan_codigo: "corporativo", codigo_asignado: "corporativo", puede_cancelar: true, si_cancela_hasta: "2026-12-31", si_cancela_vuelve_a: "pago" });
    expect(html).toContain("si cancelas hoy vuelves a Premium");
    expect(html).toContain("Entiendo que vuelvo a Premium hasta el");
    expect(html).not.toContain("tu plan sigue activo hasta el");
  });

  it("el cobro mensual se ve solo si hay algo pendiente (con el cobro apagado viene nulo)", async () => {
    expect(await pagina({ cobro_mensual: null })).not.toContain("Cobro mensual");
    const html = await pagina({
      cobro_mensual: {
        estado: "vencido",
        total_clp: 45000,
        transferencia_datos: null,
        correo_comprobante: "pagos@abasto.test",
        pendientes: [{ id: "c", periodo: "2026-12-01", mes: "diciembre de 2026", plan_codigo: "pago", monto_clp: 45000, vence_el: "2026-12-11", estado_mora: "vencido", referencia: "AB-1" }],
      },
    });
    expect(html).toContain("Cobro mensual");
    expect(html).toContain("$45.000 + IVA");
    expect(html).toContain("Tienes un pago atrasado");
  });
});
