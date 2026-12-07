import { expect, it } from "vitest";

import { cuerpoCalzada, cuerpoPedido, estadoPedido, valoresDe } from "./textos";

const datos = (campos: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(campos)) f.set(k, v);
  return f;
};

it("un pedido del catálogo no manda el texto; uno fuera del catálogo manda solo el texto", () => {
  const delCatalogo = cuerpoPedido(datos({ sucursal_id: "s1", producto_id: "p1", texto_producto: "algo", cantidad: "4", motivo: " Mesón " }));
  expect(delCatalogo).toEqual({ sucursal_id: "s1", producto_id: "p1", texto_producto: null, cantidad: "4", motivo: "Mesón" });
  const fuera = cuerpoPedido(datos({ sucursal_id: "s1", producto_id: "", texto_producto: " Guante talla M ", cantidad: "5", motivo: "Clientes" }));
  expect(fuera).toMatchObject({ producto_id: null, texto_producto: "Guante talla M" });
});

it("la calzada sin nota manda null y los estados del pedido se dicen en palabras", () => {
  expect(cuerpoCalzada(datos({ producto_id: "p", sucursal_id: "s", cantidad: "2", referencia_cliente: " COT-1 ", necesita_para: "2026-12-20", nota: "" }))).toEqual({
    producto_id: "p", sucursal_id: "s", cantidad: "2", referencia_cliente: "COT-1", necesita_para: "2026-12-20", nota: null,
  });
  expect(estadoPedido("pendiente", null)).toBe("Esperando al comprador");
  expect(estadoPedido("aceptada", null)).toBe("Aceptado");
  expect(estadoPedido("rechazada", "No lo trabajamos")).toBe("Rechazado: No lo trabajamos");
  expect(valoresDe(datos({ clave: "k", cantidad: "3" }))).toEqual({ cantidad: "3" });
});
