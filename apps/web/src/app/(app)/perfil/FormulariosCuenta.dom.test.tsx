// @vitest-environment jsdom
import { act, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const m = vi.hoisted(() => ({ cambiarNombre: vi.fn(), cambiarContrasena: vi.fn(), eliminarCuenta: vi.fn() }));
vi.mock("./acciones_cuenta", () => m);

import { CambiarContrasena, CambiarNombre, EliminarCuenta } from "./FormulariosCuenta";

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

async function mostrar(nodo: ReactNode): Promise<void> {
  await act(async () => raiz.render(nodo));
}

/** Los textos de las etiquetas, comprobando que cada campo visible tenga la suya. */
function etiquetas(): string[] {
  return [...contenedor.querySelectorAll<HTMLInputElement>("input:not([type=hidden])")].map((campo) => {
    const etiqueta = contenedor.querySelector(`label[for="${campo.id}"]`);
    expect(etiqueta, campo.id).not.toBeNull();
    return etiqueta?.textContent ?? "";
  });
}

test("cada campo tiene su etiqueta y las contraseñas su autocompletado", async () => {
  await mostrar(
    <>
      <CambiarNombre nombre="Ana Prueba" revision={4} />
      <CambiarContrasena largoMinimo={10} segundaClave={false} />
      <EliminarCuenta metodo="contrasena" minutos={10} />
    </>,
  );
  expect(etiquetas()).toEqual(["Nombre", "Contraseña actual", "Contraseña nueva", "Repite la contraseña nueva", "Tu contraseña", "Escribe ELIMINAR para confirmar"]);
  expect([...contenedor.querySelectorAll("input[type=password]")].map((i) => i.getAttribute("autocomplete"))).toEqual([
    "current-password",
    "new-password",
    "new-password",
    "current-password",
  ]);
  expect(contenedor.querySelector<HTMLInputElement>("input[name=revision]")?.value).toBe("4");
  expect(contenedor.textContent).toContain("Al menos 10 caracteres");
});

test("la baja pide el código con la segunda clave y nada más que la confirmación con solo Google", async () => {
  await mostrar(<EliminarCuenta metodo="codigo" minutos={10} />);
  expect(etiquetas()).toEqual(["Código de tu app de segunda clave", "Escribe ELIMINAR para confirmar"]);
  await mostrar(<EliminarCuenta metodo="proveedor" minutos={10} />);
  expect(etiquetas()).toEqual(["Escribe ELIMINAR para confirmar"]);
  expect(contenedor.textContent).toContain("hace menos de 10 minutos");
});

test("un error se anuncia como alerta, recibe el foco y conserva el nombre escrito", async () => {
  m.cambiarNombre.mockResolvedValue({ error: "Tu nombre debe tener entre 2 y 80 caracteres.", nombre: "A" });
  await mostrar(<CambiarNombre nombre="Ana Prueba" revision={1} />);
  await act(async () => contenedor.querySelector("form")?.requestSubmit());
  const alerta = contenedor.querySelector("[role=alert]");
  expect(alerta?.textContent).toContain("entre 2 y 80");
  expect(document.activeElement?.contains(alerta)).toBe(true);
  expect(contenedor.querySelector<HTMLInputElement>("#nombre")?.value).toBe("A");
});
