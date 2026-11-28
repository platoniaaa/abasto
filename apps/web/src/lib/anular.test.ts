import { describe, expect, it } from "vitest";

import { MOTIVOS_ANULACION, cuerpoAnulacion, opcionesDeAnulacion } from "./anular";

const base = { estado: "enviada", conRecepciones: false, despachada: false, esAdministrador: true, puedeEditar: true, conCorreo: true };

describe("Anular una OC (04 RF-COM-019)", () => {
  it("ofrece el catálogo de §3.0 sin TOLERANCIA, que usa solo el sistema", () => {
    const codigos = MOTIVOS_ANULACION.map((m) => m.codigo);
    expect(codigos).toContain("PROVEEDOR_NO_LA_TOMARA");
    expect(codigos).toContain("OTRO");
    expect(codigos).not.toContain("TOLERANCIA");
  });

  it("una enviada sin recepciones la anula solo un Administrador y puede avisar al proveedor", () => {
    expect(opcionesDeAnulacion(base)).toEqual({ mostrar: true, ofrecerAviso: true, avisoHabilitado: true, advertenciaEnviada: true });
    expect(opcionesDeAnulacion({ ...base, esAdministrador: false }).mostrar).toBe(false);
  });

  it("sin correo de pedidos el aviso se muestra deshabilitado", () => {
    expect(opcionesDeAnulacion({ ...base, conCorreo: false })).toMatchObject({ ofrecerAviso: true, avisoHabilitado: false });
  });

  it("antes del envío no hay aviso; con recepciones, cerrada, anulada o despachada no se anula", () => {
    expect(opcionesDeAnulacion({ ...base, estado: "borrador", esAdministrador: false })).toEqual({
      mostrar: true,
      ofrecerAviso: false,
      avisoHabilitado: false,
      advertenciaEnviada: false,
    });
    for (const cambio of [
      { conRecepciones: true },
      { estado: "recepcion_parcial" },
      { estado: "cerrada" },
      { estado: "cerrada_con_faltante" },
      { estado: "anulada" },
      { despachada: true },
      { puedeEditar: false },
    ]) {
      expect(opcionesDeAnulacion({ ...base, ...cambio }).mostrar, JSON.stringify(cambio)).toBe(false);
    }
  });

  it("el aviso al proveedor va solo si la persona marcó la casilla", () => {
    const datos = new FormData();
    datos.set("motivo", "OTRO");
    datos.set("motivo_texto", "  Cambiamos de proveedor ");
    expect(cuerpoAnulacion(datos)).toEqual({ motivo: "OTRO", motivo_texto: "Cambiamos de proveedor", avisar_proveedor: false });
    datos.set("avisar_proveedor", "si");
    expect(cuerpoAnulacion(datos).avisar_proveedor).toBe(true);
    const sinTexto = new FormData();
    sinTexto.set("motivo", "YA_NO_SE_NECESITA");
    expect(cuerpoAnulacion(sinTexto)).toEqual({ motivo: "YA_NO_SE_NECESITA", motivo_texto: null, avisar_proveedor: false });
  });
});
