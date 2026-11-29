import { expect, test } from "vitest";

import type { RespuestaApi } from "../api";
import { QUITAR_EJEMPLO_DISPONIBLE, resultadoDeQuitar, TEXTO_EN_USO, TEXTO_SIN_PERMISO, TEXTO_SIN_QUITAR } from "./quitar";

const mal = (estado: number, codigo: string, mensaje: string): RespuestaApi<unknown> => ({ ok: false, estado, error: { codigo, mensaje }, cabeceras: new Headers() });

test("la API ya sabe quitar el ejemplo: el botón está encendido", () => {
  expect(QUITAR_EJEMPLO_DISPONIBLE).toBe(true);
});

test("204: listo", () => {
  expect(resultadoDeQuitar({ ok: true, estado: 204, datos: undefined, cabeceras: new Headers() })).toEqual({ ok: true });
});

test("403: dice quién puede", () => {
  expect(resultadoDeQuitar(mal(403, "SIN_PERMISO", "No tienes permiso para editar los proveedores."))).toEqual({ ok: false, mensaje: TEXTO_SIN_PERMISO });
});

test("409: muestra el mensaje de la API, que nombra la orden; sin mensaje, uno claro", () => {
  const mensaje = "No pudimos quitar el ejemplo: la orden de compra N° 3 ya salió y usa productos del ejemplo.";
  expect(resultadoDeQuitar(mal(409, "EJEMPLO_EN_USO", mensaje))).toEqual({ ok: false, mensaje });
  expect(resultadoDeQuitar(mal(409, "EJEMPLO_EN_USO", ""))).toEqual({ ok: false, mensaje: TEXTO_EN_USO });
});

test("una API publicada sin la ruta (404 o 405) dice que todavía no se puede", () => {
  expect(resultadoDeQuitar(mal(404, "NO_ENCONTRADO", "No encontramos lo que buscas."))).toEqual({ ok: false, mensaje: TEXTO_SIN_QUITAR });
  expect(resultadoDeQuitar(mal(405, "ERROR_INTERNO", "x"))).toEqual({ ok: false, mensaje: TEXTO_SIN_QUITAR });
});

test("otro error: el mensaje de la API", () => {
  expect(resultadoDeQuitar(mal(503, "SERVICIO_NO_DISPONIBLE", "El servicio no está disponible."))).toEqual({ ok: false, mensaje: "El servicio no está disponible." });
});
