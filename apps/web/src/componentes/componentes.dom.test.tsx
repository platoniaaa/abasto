// @vitest-environment jsdom
import { act, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeAll, beforeEach, expect, test, vi } from "vitest";

import type { ErrorApi } from "../lib/errores_api";
import { estadoDeError, type EstadoFormulario } from "../lib/formulario";
import { Aviso } from "./Aviso";
import { Boton } from "./Boton";
import { Campo } from "./Campo";
import { Dialogo } from "./Dialogo";
import { Formulario } from "./Formulario";
import { Tabla } from "./Tabla";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let contenedor: HTMLElement;
let raiz: Root;

beforeAll(() => {
  // jsdom no trae `showModal` ni `close` en <dialog>.
  HTMLDialogElement.prototype.showModal = vi.fn(function (this: HTMLDialogElement) {
    this.open = true;
  });
  HTMLDialogElement.prototype.close = vi.fn(function (this: HTMLDialogElement) {
    this.open = false;
    this.dispatchEvent(new Event("close"));
  });
});

beforeEach(() => {
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
});

afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
  vi.clearAllMocks();
});

async function mostrar(nodo: ReactNode): Promise<void> {
  await act(async () => {
    raiz.render(nodo);
  });
}

const ERROR_VALIDACION: ErrorApi = {
  codigo: "VALIDACION",
  mensaje: "Revisa los datos marcados.",
  detalle: {},
  campos: [
    { campo: "nombre", codigo: "FUERA_DE_RANGO", mensaje: "Escribe entre 2 y 80 caracteres." },
    { campo: "nombre", codigo: "REQUERIDO", mensaje: "Este campo es obligatorio." },
  ],
  traza_id: "3f2a",
};

test("D37 · Boton: tipo button por defecto, variante y estado cargando", async () => {
  await mostrar(
    <>
      <Boton>Guardar</Boton>
      <Boton variante="secundario" pequeno>
        Volver
      </Boton>
      <Boton cargando>Enviando</Boton>
    </>,
  );
  const [normal, secundario, ocupado] = Array.from(contenedor.querySelectorAll("button"));
  expect(normal?.getAttribute("type")).toBe("button");
  expect(normal?.className).toBe("boton boton--primario");
  expect(secundario?.className).toBe("boton boton--secundario boton--pequeno");
  expect(ocupado?.disabled).toBe(true);
  expect(ocupado?.getAttribute("aria-busy")).toBe("true");
  expect(normal?.hasAttribute("aria-busy")).toBe(false);
});

test("D37 · Aviso: el error se anuncia como alerta y el resto como estado, con la variante dicha en palabras", async () => {
  await mostrar(
    <>
      <Aviso variante="error">Algo falló</Aviso>
      <Aviso>Una nota</Aviso>
    </>,
  );
  const [error, nota] = Array.from(contenedor.querySelectorAll(".aviso"));
  expect(error?.getAttribute("role")).toBe("alert");
  expect(error?.textContent).toBe("Error: Algo falló");
  expect(nota?.getAttribute("role")).toBe("status");
  expect(nota?.textContent).toBe("Información: Una nota");
});

test("D37 · Campo: etiqueta asociada, ayuda enlazada y sin aria-invalid cuando no hay error", async () => {
  await mostrar(<Campo nombre="nombre" etiqueta="Nombre" ayuda="Como en tu carnet." requerido />);
  const entrada = contenedor.querySelector("input") as HTMLInputElement;
  expect(contenedor.querySelector("label")?.getAttribute("for")).toBe(entrada.id);
  expect(contenedor.querySelector("label")?.textContent).toBe("Nombre (obligatorio)");
  expect(entrada.getAttribute("aria-describedby")).toBe("campo-nombre-ayuda");
  expect(entrada.getAttribute("aria-required")).toBe("true");
  expect(entrada.hasAttribute("aria-invalid")).toBe(false);
  expect(entrada.hasAttribute("required")).toBe(false);
});

test("D37 · Formulario: el error de la API aparece en el resumen y junto a su campo, sin mostrar el código", async () => {
  const accion = vi.fn(async (_anterior: EstadoFormulario, datos: FormData) => estadoDeError(ERROR_VALIDACION, datos));
  await mostrar(
    <Formulario accion={accion} textoEnviar="Guardar">
      <Campo nombre="nombre" etiqueta="Nombre" />
      <Campo nombre="contrasena" etiqueta="Contraseña" tipo="password" />
    </Formulario>,
  );
  const formulario = contenedor.querySelector("form") as HTMLFormElement;
  expect(formulario.noValidate).toBe(true);
  (contenedor.querySelector("#campo-nombre") as HTMLInputElement).value = "A";
  (contenedor.querySelector("#campo-contrasena") as HTMLInputElement).value = "secreta-123";
  await act(async () => {
    formulario.requestSubmit();
  });
  expect(accion).toHaveBeenCalledTimes(1);
  expect(contenedor.querySelector(".formulario__resumen")?.textContent).toBe("Error: Revisa los datos marcados.");
  const nombre = contenedor.querySelector("#campo-nombre") as HTMLInputElement;
  expect(nombre.getAttribute("aria-invalid")).toBe("true");
  expect(nombre.getAttribute("aria-describedby")).toBe("campo-nombre-error");
  expect(contenedor.querySelector("#campo-nombre-error")?.textContent).toBe("Escribe entre 2 y 80 caracteres.");
  expect(nombre.value).toBe("A");
  expect((contenedor.querySelector("#campo-contrasena") as HTMLInputElement).value).toBe("");
  expect(contenedor.textContent).not.toContain("VALIDACION");
  expect(document.activeElement).toBe(contenedor.querySelector(".formulario__resumen"));
});

test("D37 · Dialogo: se abre y se cierra, y avisa a quien lo usa cuando se cierra por dentro", async () => {
  const alCerrar = vi.fn();
  await mostrar(
    <Dialogo abierto titulo="Confirma con tu contraseña" onCerrar={alCerrar}>
      <p>Para dar el rol Administrador.</p>
    </Dialogo>,
  );
  const dialogo = contenedor.querySelector("dialog") as HTMLDialogElement;
  expect(HTMLDialogElement.prototype.showModal).toHaveBeenCalledTimes(1);
  expect(dialogo.getAttribute("aria-labelledby")).toBe(dialogo.querySelector("h2")?.id);
  expect(dialogo.querySelector("h2")?.textContent).toBe("Confirma con tu contraseña");
  await act(async () => {
    (dialogo.querySelector(".dialogo__acciones button") as HTMLButtonElement).click();
  });
  expect(alCerrar).toHaveBeenCalledTimes(1);
  await mostrar(
    <Dialogo abierto={false} titulo="Confirma con tu contraseña" onCerrar={alCerrar}>
      <p>Para dar el rol Administrador.</p>
    </Dialogo>,
  );
  expect(dialogo.open).toBe(false);
});

test("D37 · Tabla: título, columnas con alcance, números a la derecha y fila vacía con su texto", async () => {
  type Fila = { id: string; nombre: string; usuarios: number };
  const columnas = [
    { clave: "nombre", titulo: "Sucursal", celda: (f: Fila) => f.nombre },
    { clave: "usuarios", titulo: "Usuarios", celda: (f: Fila) => f.usuarios, numerica: true },
  ];
  await mostrar(<Tabla titulo="Sucursales" columnas={columnas} filas={[{ id: "a", nombre: "Principal", usuarios: 2 }]} clave={(f) => f.id} vacio="Aún no hay sucursales." />);
  expect(contenedor.querySelector("caption")?.textContent).toBe("Sucursales");
  expect(Array.from(contenedor.querySelectorAll("th")).map((th) => [th.textContent, th.getAttribute("scope"), th.className])).toEqual([
    ["Sucursal", "col", ""],
    ["Usuarios", "col", "num"],
  ]);
  expect(contenedor.querySelector("tbody td.num")?.textContent).toBe("2");
  expect(contenedor.querySelector(".tabla-cont")?.getAttribute("role")).toBe("region");
  await mostrar(<Tabla titulo="Sucursales" columnas={columnas} filas={[]} clave={(f: Fila) => f.id} vacio="Aún no hay sucursales." />);
  const vacia = contenedor.querySelector("tbody td") as HTMLTableCellElement;
  expect(vacia.textContent).toBe("Aún no hay sucursales.");
  expect(vacia.colSpan).toBe(2);
});
