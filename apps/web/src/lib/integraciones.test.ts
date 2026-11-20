import { describe, expect, it } from "vitest";

import { estadoConector, fechaHora, fuentesDesdeFormulario } from "./integraciones";

const base = { activo: true, fallas_seguidas: 0, ultimo_error: null, ultima_exitosa_en: "2026-11-20T10:00:00Z" };

describe("estadoConector", () => {
  it("dice en una frase cómo está el conector", () => {
    expect(estadoConector(base)).toEqual({ texto: "Conectado", chip: "verde" });
    expect(estadoConector({ ...base, activo: false }).texto).toBe("Pausado");
    expect(estadoConector({ ...base, fallas_seguidas: 2, ultimo_error: "El sistema respondió 503" })).toEqual({ texto: "Con error (2 seguidas)", chip: "rojo" });
    expect(estadoConector({ ...base, ultimo_error: "Algunas filas no se guardaron" }).chip).toBe("amarillo");
    expect(estadoConector({ ...base, ultima_exitosa_en: null }).texto).toBe("Sin sincronizar");
  });
});

describe("fuentesDesdeFormulario", () => {
  it("toma una fuente por tipo: un enlace https o una carpeta con su patrón", () => {
    const datos = new FormData();
    datos.set("fuente_stock", " https://exportaciones.cliente.test/stock.csv ");
    datos.set("fuente_ventas", "ventas");
    datos.set("patron_ventas", "*.xlsx");
    datos.set("fuente_productos", "");
    expect(fuentesDesdeFormulario(datos)).toEqual([
      { tipo: "stock", url: "https://exportaciones.cliente.test/stock.csv" },
      { tipo: "ventas", carpeta: "ventas", patron: "*.xlsx" },
    ]);
  });
});

describe("fechaHora", () => {
  it("muestra un guion sin fecha y la hora de Santiago con fecha", () => {
    expect(fechaHora(null)).toBe("—");
    expect(fechaHora("2026-11-20T13:05:00Z")).toContain("20-11-2026");
  });
});
