// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type { SolicitudPanel } from "../../lib/plataforma";
import { PrecioAcordado } from "./PrecioAcordado";

vi.mock("./acciones", () => ({ avanzarSolicitud: vi.fn(), anotarSolicitud: vi.fn() }));

import { Solicitud } from "./Solicitud";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
});

afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
});

function escribir(valor: string) {
  const campo = contenedor.querySelector("input") as HTMLInputElement;
  const poner = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
  act(() => {
    poner?.call(campo, valor);
    campo.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

test("con contrato anual muestra el total de 12 meses antes de guardar", () => {
  act(() => raiz.render(<PrecioAcordado id="p" anual />));
  expect(contenedor.textContent).not.toContain("Total anual");
  escribir("150000");
  expect(contenedor.textContent).toContain("Total anual: $1.800.000 + IVA (12 meses de $150.000).");
});

test("mes a mes no habla de un total anual", () => {
  act(() => raiz.render(<PrecioAcordado id="p" anual={false} inicial={150000} />));
  expect(contenedor.textContent).toContain("Se cobran $150.000 + IVA al mes.");
  expect(contenedor.textContent).not.toContain("anual");
});

const ACTIVA: SolicitudPanel = {
  id: "s1",
  plan_codigo: "pago",
  periodicidad: "anual",
  condiciones: { precio_acordado_clp: 150000, puesta_en_marcha_a_pagar_uf: 5 },
  transferencia_pendiente: true,
  transferencia_monto: "$1.800.000 + IVA al año, más 5 UF + IVA de puesta en marcha",
  transferencia_atrasada: false,
  transferencia_confirmar_antes_de: "2026-12-01T12:00:00Z",
  transferencia_confirmada_en: null,
  empresa_id: "e1",
  empresa: "Ferretería Uno",
  estado: "activo",
  origen: "desde_abasto",
  contacto_nombre: "Ana",
  contacto_correo: "ana@abasto.test",
  contacto_telefono: null,
  sucursales_estimadas: null,
  fecha_llamada: null,
  notas_cliente: null,
  notas: null,
  creado_en: "2026-11-20T12:00:00Z",
  dias_en_estado: 1,
  revision: 3,
};

test("al confirmar, el panel muestra el monto anual y deja corregirlo con su motivo y el código", () => {
  act(() => raiz.render(<Solicitud s={ACTIVA} destino="/plataforma/solicitudes" />));
  expect(contenedor.textContent).toContain("$1.800.000 + IVA al año, más 5 UF + IVA de puesta en marcha");
  expect(contenedor.textContent).not.toContain("undefined");
  const form = contenedor.querySelector('form[aria-label="Corregir el monto"]');
  expect(form?.querySelector<HTMLInputElement>('[name="precio_acordado_clp"]')?.value).toBe("150000");
  expect(form?.querySelector<HTMLInputElement>('[name="puesta_en_marcha_uf"]')?.value).toBe("5");
  expect(form?.querySelector('[name="motivo"][required]')).not.toBeNull();
  expect(form?.querySelector('[name="codigo_2fa"]')).not.toBeNull();
  expect(form?.textContent).toContain("Total anual: $1.800.000 + IVA");
});

test("si el cliente canceló sin pagar, el fundador confirma o anula la transferencia con motivo, sin corregirla", () => {
  act(() => raiz.render(<Solicitud s={{ ...ACTIVA, estado: "cancelada", transferencia_atrasada: true }} destino="/x" />));
  expect(contenedor.textContent).toContain("El cliente canceló sin que confirmaras su transferencia");
  expect(contenedor.textContent).toContain("Cancelada por el cliente");
  expect(contenedor.textContent).toContain("Confirmar transferencia");
  const anular = contenedor.querySelector('form[aria-label="Anular la transferencia"]');
  expect(anular?.querySelector('[name="motivo"][required]')).not.toBeNull();
  expect(contenedor.querySelector('form[aria-label="Corregir el monto"]')).toBeNull();
  act(() => raiz.render(<Solicitud s={ACTIVA} destino="/x" />));
  expect(contenedor.querySelector('form[aria-label="Anular la transferencia"]')).toBeNull(); // activa: no se anula
});

test("sin transferencia pendiente, reabrirla está solo en la ficha de la empresa y mientras no se confirme", () => {
  const nunca = { ...ACTIVA, transferencia_pendiente: false, transferencia_monto: null, transferencia_confirmar_antes_de: null };
  act(() => raiz.render(<Solicitud s={nunca} destino="/x" conEmpresa={false} />));
  expect(contenedor.querySelector("form[aria-label]")).toBeNull(); // nunca hubo una pendiente: no hay qué reabrir
  const sin = { ...nunca, condiciones: { ...ACTIVA.condiciones, transferencia_quitada_en: "2026-11-22T12:00:00Z" } };
  act(() => raiz.render(<Solicitud s={sin} destino="/x" />));
  expect(contenedor.querySelector("form[aria-label]")).toBeNull();
  act(() => raiz.render(<Solicitud s={sin} destino="/x" conEmpresa={false} />));
  const reabrir = contenedor.querySelector('form[aria-label="Volver a pedir la transferencia"]');
  // La puesta en marcha pudo pagarse con la factura: no viene escrita.
  const puesta = reabrir?.querySelector<HTMLInputElement>('[name="puesta_en_marcha_uf"]');
  expect([puesta?.value, puesta?.required]).toEqual(["", true]);
  act(() => raiz.render(<Solicitud s={{ ...sin, transferencia_confirmada_en: "2026-11-21T12:00:00Z" }} destino="/x" conEmpresa={false} />));
  expect(contenedor.querySelector("form[aria-label]")).toBeNull();
});

const CAMBIO = { plan_actual: "pago", ultimo_dia: "2026-12-26", sube: true, dias: 10, credito_clp: 20000, avisos: [] };
const INTEGRANDO: SolicitudPanel = { ...ACTIVA, plan_codigo: "corporativo", periodicidad: "mensual", condiciones: null, estado: "integrando", transferencia_pendiente: false, transferencia_monto: null, cambio_de_plan: CAMBIO };

test("al activar un cambio de plan viene el descuento sugerido y muestra el primer pago", () => {
  act(() => raiz.render(<Solicitud s={INTEGRANDO} destino="/x" />));
  expect(contenedor.textContent).toContain("Canceló Premium, pero lo tiene pagado hasta el");
  const descuento = () => contenedor.querySelector<HTMLInputElement>('[name="descuento_dias_clp"]');
  expect([descuento()?.value, descuento()?.required]).toEqual(["20000", true]);
  escribir("150000");
  expect(contenedor.textContent).toContain("Primer pago: $130.000 + IVA.");
  escribir("5000"); // el primer pago no alcanza para todo el descuento
  expect(descuento()?.value).toBe("5000");
  expect(contenedor.textContent).toContain("quedan $15.000 a favor del cliente");
});

test("al corregir el monto se ve y se puede cambiar el descuento; si pasó por factura, parte en 0", () => {
  const condiciones = { precio_acordado_clp: 150000, cambio_de_plan: { plan_anterior: "pago", dias: 10, descuento_clp: 20000, saldo_a_favor_clp: 0 } };
  const activa = { ...ACTIVA, periodicidad: "mensual", condiciones };
  act(() => raiz.render(<Solicitud s={activa} destino="/x" />));
  expect(contenedor.querySelector<HTMLInputElement>('[name="descuento_dias_clp"]')?.value).toBe("20000");
  expect(contenedor.textContent).toContain("Primer pago: $130.000 + IVA.");
  act(() => raiz.unmount());
  raiz = createRoot(contenedor);
  const facturada = { ...activa, transferencia_pendiente: false, condiciones: { ...condiciones, transferencia_quitada_en: "2026-11-22T12:00:00Z" } };
  act(() => raiz.render(<Solicitud s={facturada} destino="/x" conEmpresa={false} />));
  expect(contenedor.querySelector<HTMLInputElement>('[name="descuento_dias_clp"]')?.value).toBe("0");
  expect(contenedor.textContent).toContain("Déjalo en 0 si ya lo descontaste en la factura.");
});

test("sin un precio en pesos no inventa el descuento, y al bajar de plan no deja activar antes de tiempo", () => {
  act(() => raiz.render(<Solicitud s={{ ...INTEGRANDO, cambio_de_plan: { ...CAMBIO, credito_clp: null, avisos: ["Calcula tú el descuento."] } }} destino="/x" />));
  expect(contenedor.querySelector<HTMLInputElement>('[name="descuento_dias_clp"]')?.value).toBe("");
  expect(contenedor.textContent).toContain("Calcula tú el descuento.");
  act(() => raiz.render(<Solicitud s={{ ...INTEGRANDO, plan_codigo: "pago", cambio_de_plan: { ...CAMBIO, plan_actual: "corporativo", sube: false } }} destino="/x" />));
  expect(contenedor.textContent).toContain("Podrás activar Premium desde el día siguiente");
  expect(contenedor.querySelector('form[aria-label="Activar el plan elegido"]')).toBeNull();
  act(() => raiz.render(<Solicitud s={{ ...INTEGRANDO, cambio_de_plan: null }} destino="/x" />));
  expect(contenedor.querySelector('[name="descuento_dias_clp"]')).toBeNull();
});
