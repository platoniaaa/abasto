import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "vitest";

import { codigoDeError, elegibles, idDeAviso, rutaDeAviso, textoContador, textoDeError } from "./avisos";

test("RF-PLAT-111.CA4 · las páginas a las que llevan los correos existen", () => {
  for (const ruta of ["(app)/avisos", "(app)/perfil/avisos", "(app)/perfil", "(acceso)/recuperar-contrasena"]) {
    expect(existsSync(resolve(__dirname, "../app", ruta, "page.tsx")), ruta).toBe(true);
  }
});

test("solo se ofrecen los avisos opcionales que existen hoy", () => {
  const p = (evento: string, es_obligatorio = false) => ({ evento, por_correo: true, es_obligatorio, por_defecto: true });
  expect(elegibles([p("oc.atrasada"), p("corrida.fallida"), p("oc.por_aprobar", true)]).map((x) => x.nombre)).toEqual(["Una orden de compra está atrasada"]);
});

test("cada casilla dice por dónde llega ese aviso, como lo manda la API", () => {
  const api = readFileSync(resolve(__dirname, "../../../api/src/abasto_api/push/envio.py"), "utf8");
  const push = [...api.slice(api.indexOf("EVENTOS_PUSH: Final"), api.indexOf("URGENTES")).matchAll(/"([a-z_]+\.[a-z_]+)"/g)].map((x) => x[1]);
  const todos = ["oc.por_aprobar", "oc.atrasada", "ia.tope_cercano", "ia.tope_alcanzado", "invitacion.aceptada", "empresa.limite_alcanzado", "empresa.creada"];
  for (const { evento, medio } of elegibles(todos.map((e) => ({ evento: e, por_correo: true, es_obligatorio: false, por_defecto: true })))) {
    expect(medio, evento).toBe(push.includes(evento) ? "correo y teléfono" : "solo correo");
  }
});

test("un aviso solo abre rutas internas conocidas", () => {
  expect(rutaDeAviso({ entidad: "orden_compra", entidad_id: "11111111-1111-4111-8111-111111111111" })).toBe("/ordenes/11111111-1111-4111-8111-111111111111");
  expect(rutaDeAviso({ entidad: "orden_compra", entidad_id: "../plan" })).toBe("/ordenes/..%2Fplan");
  expect(rutaDeAviso({ entidad: "orden_compra", entidad_id: null })).toBeNull();
  expect(rutaDeAviso({ entidad: "otra", entidad_id: "x" })).toBeNull();
});

test("por la URL solo viaja un código de la lista: un texto libre no se muestra", () => {
  expect(textoDeError(codigoDeError("NO_ENCONTRADO"))).toContain("no está en tu bandeja");
  expect(textoDeError(codigoDeError("VALIDACION"))).toContain("No pudimos guardar");
  for (const libre of ["Llama al 123 para recuperar tu cuenta", "toString", "__proto__", "", undefined]) expect(textoDeError(libre)).toBeNull();
});

test("el contador del menú", () => {
  expect([0, 3, 9, 10].map(textoContador)).toEqual(["Avisos", "Avisos (3)", "Avisos (9)", "Avisos (9+)"]);
});

test("un id que no es UUID se descarta", () => {
  expect(idDeAviso("11111111-1111-4111-8111-111111111111")).not.toBeNull();
  for (const malo of ["AAA", "../x", "", null, undefined, ["a"]]) expect(idDeAviso(malo)).toBeNull();
});
