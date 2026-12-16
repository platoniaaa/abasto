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
