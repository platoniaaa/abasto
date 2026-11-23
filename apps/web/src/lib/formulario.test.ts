import { expect, test } from "vitest";

import { esErrorApi, type ErrorApi, mensajesPorCampo } from "./errores_api";
import { ESTADO_INICIAL, estadoDeError, estadoDeExito, valoresVisibles } from "./formulario";

const ERROR: ErrorApi = {
  codigo: "VALIDACION",
  mensaje: "Revisa los datos marcados.",
  detalle: {},
  campos: [
    { campo: "nombre", codigo: "FUERA_DE_RANGO", mensaje: "Escribe entre 2 y 80 caracteres." },
    { campo: "nombre", codigo: "REQUERIDO", mensaje: "Este campo es obligatorio." },
    { campo: "lineas[2].cantidad", codigo: "DEBE_SER_POSITIVO", mensaje: "Debe ser mayor que cero." },
  ],
  traza_id: "3f2a",
};

test("D37 · el primer mensaje de cada campo gana y la ruta JSON se deja tal cual", () => {
  expect(mensajesPorCampo(ERROR)).toEqual({
    nombre: "Escribe entre 2 y 80 caracteres.",
    "lineas[2].cantidad": "Debe ser mayor que cero.",
  });
});

test("D37 · reconoce el formato único de error de 07 RF-API-003", () => {
  expect(esErrorApi(ERROR)).toBe(true);
  expect(esErrorApi({ codigo: "X", mensaje: "y" })).toBe(false);
  expect(esErrorApi(null)).toBe(false);
});

test("D37 · el formulario no devuelve al navegador las contraseñas ni los tokens", () => {
  const datos = new FormData();
  datos.set("nombre", "Ana");
  datos.set("correo", "ana@abasto.test");
  datos.set("contrasena", "clave-secreta-1");
  datos.set("contrasena_nueva", "clave-secreta-2");
  datos.set("token", "abc");
  datos.set("archivo", new File(["x"], "x.csv"));
  expect(valoresVisibles(datos)).toEqual({ nombre: "Ana", correo: "ana@abasto.test" });
  expect(estadoDeError(ERROR, datos)).toEqual({ error: ERROR, exito: null, valores: { nombre: "Ana", correo: "ana@abasto.test" } });
});

test("D37 · estados de partida y de éxito", () => {
  expect(ESTADO_INICIAL).toEqual({ error: null, exito: null, valores: {} });
  expect(estadoDeExito("Guardamos los cambios.")).toEqual({ error: null, exito: "Guardamos los cambios.", valores: {} });
});
