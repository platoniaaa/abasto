import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const puedo = vi.fn(async () => true);
vi.mock("../../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../../lib/rol", () => ({ puedo: () => puedo() }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));
vi.mock("../../../../componentes/app/PieHistorial", () => ({ PieHistorial: () => null }));

import type { Sugerencia } from "../Lista";
import type { VistaModelos } from "../modelos/TablaModelos";
import DetalleSugerencia, { type Detalle } from "./page";

const S: Sugerencia = {
  id: "s1", codigo: "AR-1", descripcion: "Producto Uno", sucursal: "Casa matriz", proveedor: "Proveedor Uno", dd: 5,
  stock_fisico: 30, transito: 0, nivel_objetivo: 60, sugerido: 36, costo_unitario_clp: 1000, es_riesgo_quiebre: true,
  dias_para_agotar: 6, exceso: 0, motivo_texto: "Te falta para llegar a tu nivel objetivo.", explicacion: ["Datos: 4 meses."],
  cantidad_ajustada: null, motivo_ajuste: null, cantidad_final: 36, modo: "periodico", producto_id: "p1", banda_historia: "verde",
};
const DETALLE: Detalle = {
  sugerencia: S,
  ventas: [],
  formula: {
    simbolica: "Q = S − IP;  S = d·(E + R + L) + SS",
    con_numeros: "Q = 60 − 30 = 30 → 36 u. (caja de 12, mínimo 24)",
  },
  datos_usados: {
    meses_ventas: 14, dias_ventas: 430, banda_historia: "verde", plazo_dias_habiles: 7, fuente_plazo: "declarado",
    fuente_plazo_texto: "el plazo que declaraste", n_recepciones_plazo: 0, stock: 30, transito: 0, comprometido: 2,
    semaforo: "amarillo", semaforo_motivos: ["Tienes pocos meses de historia", "Uso el plazo que declaraste"],
  },
  explicacion_pasos: [],
  modelo_elegido_por_ti: false,
  politica_elegida: null,
  detalle_incompleto: null,
};
const VISTA: VistaModelos = {
  alcance: "producto",
  n_productos: 1,
  n_filas: 1,
  opciones: [
    { modo: "periodico", texto_modo: "reposición periódica", sugerido: 36, monto_clp: 36000, cobertura_dias_habiles: 13.2, cobertura_dias_corridos: 18.3, es_actual: true, es_del_motor: true, bloqueado: null, nota: null, es_provisional: false, n_actual: 1, n_del_motor: 1, todas_bloqueadas: false },
    { modo: "minimo_fijo", texto_modo: "mínimo fijo", sugerido: 48, monto_clp: 48000, cobertura_dias_habiles: 15.6, cobertura_dias_corridos: 21.6, es_actual: false, es_del_motor: false, bloqueado: null, nota: "Sin un mínimo fijado, uso uno provisional de 60 u.", es_provisional: false, n_actual: 0, n_del_motor: 0, todas_bloqueadas: false },
    { modo: "no_comprar", texto_modo: "no comprar", sugerido: 0, monto_clp: 0, cobertura_dias_habiles: 6, cobertura_dias_corridos: 8.3, es_actual: false, es_del_motor: false, bloqueado: "Es un producto crítico: para dejar de tenerlo, cámbialo en el producto mismo.", nota: null, es_provisional: false, n_actual: 0, n_del_motor: 0, todas_bloqueadas: true },
  ],
  filas: [],
  pie: "Sin contar el mínimo de compra del proveedor ni traslados entre sucursales.",
  leyenda: "Abasto sugiere, tú decides: nada se pide sin tu aprobación.",
};

const PRODUCTO = {
  id: "p1", codigo: "AR-1", descripcion: "Producto Uno", es_estacional_declarado: false, meses_alta: [] as number[],
  fechas_alta: [] as string[], factor_alta_declarado: null as number | null, revision: 4,
};
const CALENDARIO = {
  fechas: [
    { nombre: "Semana Santa", mes: 3, movil: "semana_santa" },
    { nombre: "Fiestas Patrias", mes: 9, movil: null },
  ],
};

async function pagina(detalle: Partial<Detalle>, busqueda: Record<string, string> = {}, producto = PRODUCTO): Promise<string> {
  llamarApi.mockImplementation(async (ruta: string) =>
    ruta === "/api/v1/modelos/vista_previa"
      ? { ok: true, datos: VISTA }
      : ruta === "/api/v1/productos/p1"
        ? { ok: true, datos: producto }
        : ruta === "/api/v1/fechas-especiales"
          ? { ok: true, datos: CALENDARIO }
          : { ok: true, datos: { ...DETALLE, ...detalle } },
  );
  return renderToStaticMarkup(await DetalleSugerencia({ params: Promise.resolve({ id: "s1" }), searchParams: Promise.resolve(busqueda) }));
}

describe("/sugerencias/[id]", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    puedo.mockImplementation(async () => true);
  });

  it("«¿Por qué esta cantidad?» muestra el modelo, la fórmula con números y los datos que usó", async () => {
    const html = await pagina({});
    for (const texto of [
      "¿Por qué esta cantidad?", "Modelo: <strong>Reposición periódica</strong>", "Q = S − IP;  S = d·(E + R + L) + SS",
      "Q = 60 − 30 = 30 → 36 u. (caja de 12, mínimo 24)", "Datos que usé", "14 meses de ventas (430 días).",
      "Plazo: 7 días hábiles (el plazo que declaraste).", "vendido por entregar: 2 u.", "Confianza: amarillo (revisar). Ojo: tienes pocos meses de historia; uso el plazo que declaraste.",
      "Abasto sugiere, tú decides: nada se pide sin tu aprobación.", "Paso a paso", "Datos: 4 meses.", "Cambiar modelo",
    ]) {
      expect(html).toContain(texto);
    }
    expect(llamarApi).not.toHaveBeenCalledWith("/api/v1/modelos/vista_previa", expect.anything()); // sin ?modelos=1 no calcula las opciones
    expect(html).not.toContain("lo elegiste tú");
  });

  it("si el modelo lo eligió la persona, dice cuándo y por qué", async () => {
    const html = await pagina({ modelo_elegido_por_ti: true, politica_elegida: { fecha: "2026-11-25", motivo: "lo pido por encargo" } });
    expect(html).toContain("Este modelo lo elegiste tú el 25-11-2026. Motivo: lo pido por encargo.");
    const porDefecto = { fecha: "2026-11-25", motivo: "Elegiste el modelo mínimo fijo viendo la vista previa." };
    const conPunto = await pagina({ modelo_elegido_por_ti: true, politica_elegida: porDefecto });
    expect(conPunto).toContain("Motivo: Elegiste el modelo mínimo fijo viendo la vista previa.</p>");
    expect(conPunto).not.toContain("previa..");
  });

  it("en una corrida vieja pide recalcular", async () => {
    const html = await pagina({ formula: null, datos_usados: null, detalle_incompleto: "Recalcula para ver el detalle completo." });
    expect(html).toContain("Recalcula para ver el detalle completo.");
    expect(html).not.toContain("Datos que usé");
  });

  it("Cambiar modelo: tabla con cantidad, monto y cobertura de cada modelo, marcas y filas bloqueadas", async () => {
    const html = await pagina({}, { modelos: "1" });
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/modelos/vista_previa", {
      metodo: "POST",
      cuerpo: { alcance: "producto", producto_ids: ["p1"] },
    });
    for (const texto of [
      "Cantidad", "Monto", "Días de cobertura", "Lo sugiere Abasto", "Actual", "$36.000", "13 hábiles (18 corridos)",
      "Sin un mínimo fijado, uso uno provisional de 60 u.", "Es un producto crítico", VISTA.pie, "Motivo (opcional)", "Guardar",
      "Volver al que elige Abasto",
    ]) {
      expect(html).toContain(texto);
    }
    expect(html).toContain('<input type="radio" disabled="" required="" name="modo" value="no_comprar"/>');
    expect(html).not.toContain("Sí, quiero mantener ese stock igual");
    expect(await pagina({}, { modelos: "1", confirmar: "1" })).toContain("Sí, quiero mantener ese stock igual");
    expect(html).toContain('name="minimo_fijo"'); // un producto: la persona puede escribir las unidades del mínimo
  });

  it("sin permiso de editar el motor no ofrece cambiar el modelo", async () => {
    puedo.mockImplementation(async () => false);
    const html = await pagina({}, { modelos: "1" });
    expect(html).not.toContain("Cambiar modelo");
    expect(llamarApi).toHaveBeenCalledTimes(1);
  });

  it("si el motor cree que es de temporada, ofrece confirmarlo", async () => {
    const candidato = { ...DETALLE, sugerencia: { ...S, banderas: ["ESTACIONAL_CANDIDATO"] } };
    const html = await pagina(candidato);
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/productos/p1");
    expect(html).toContain("Parece un producto de temporada: confírmalo.");
    expect(html).toContain("Sí, es de temporada");
    expect(html).not.toContain("Ya no es de temporada");
    const declarado = await pagina({ ...DETALLE, sugerencia: { ...S, banderas: ["ESTACIONAL_NO_VALIDADO"] } }, {}, { ...PRODUCTO, es_estacional_declarado: true });
    expect(declarado).toContain("Lo marcaste como de temporada.");
    expect(declarado).toContain("Ya no es de temporada");
  });

  it("si el motor ve meses fuertes, pide marcarlos con cuántas veces más vende", async () => {
    const html = await pagina({ ...DETALLE, sugerencia: { ...S, banderas: ["TEMPORADA_ALTA_CANDIDATA"] } });
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/productos/p1");
    expect(html).toContain("Meses fuertes");
    expect(html).toContain("Abasto tiene una pregunta sobre los meses en que se vende más");
    expect(html).toContain("Guardar meses fuertes");
    expect(html).not.toContain("Sí, es de temporada");
    const marcado = await pagina(
      { ...DETALLE, sugerencia: { ...S, banderas: ["TEMPORADA_ALTA_DECLARADA"] } }, {},
      { ...PRODUCTO, meses_alta: [9, 12], factor_alta_declarado: 2.5 },
    );
    expect(marcado).toContain("Lo marcaste con más venta en septiembre, diciembre.");
    expect(marcado).toContain('value="2,5"');
    expect(marcado).toContain('name="mes" checked="" value="9"');
    expect(marcado).toContain('name="mes" value="8"');
  });

  it("los meses fuertes se marcan sin bandera, también por fecha especial, y se pueden quitar", async () => {
    // Un producto nuevo (menos de 12 meses) nunca recibe bandera mientras no esté marcado: la tarjeta va igual.
    const html = await pagina({});
    expect(html).toContain("Meses fuertes");
    expect(html).toContain("Si se vende más en algunos meses o fechas, márcalos");
    expect(html).toContain('name="fecha" value="Fiestas Patrias"');
    expect(html).toContain("Semana Santa <span class=\"sec\">(marzo o abril, según el año)</span>");
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/fechas-especiales");
    const marcado = await pagina({}, {}, { ...PRODUCTO, meses_alta: [12], fechas_alta: ["Fiestas Patrias"] });
    expect(marcado).toContain("Lo marcaste con más venta en diciembre, Fiestas Patrias.");
    expect(marcado).toContain('name="fecha" checked="" value="Fiestas Patrias"');
    expect(marcado).toContain("Para quitarlos, desmarca todo y guarda.");
    // Un producto de temporada no usa meses fuertes.
    expect(await pagina({}, {}, { ...PRODUCTO, es_estacional_declarado: true })).not.toContain("Guardar meses fuertes");
  });

  it("sin la bandera o sin permiso no pregunta por la temporada", async () => {
    expect(await pagina({})).not.toContain("Sí, es de temporada");
    llamarApi.mockClear();
    puedo.mockImplementation(async () => false);
    const html = await pagina({ ...DETALLE, sugerencia: { ...S, banderas: ["ESTACIONAL_CANDIDATO"] } });
    expect(html).not.toContain("Sí, es de temporada");
    expect(llamarApi).not.toHaveBeenCalledWith("/api/v1/productos/p1");
  });
});
