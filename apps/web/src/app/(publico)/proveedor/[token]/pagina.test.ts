import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

import { expect, test } from "vitest";

const fuente = readFileSync(resolve(__dirname, "page.tsx"), "utf-8");

test("la página del proveedor es pública: fuera de (app), sin leer la sesión ni llamar a la API como persona", () => {
  expect(existsSync(resolve(__dirname, "../../../(app)/proveedor"))).toBe(false);
  expect(fuente).not.toMatch(/sesionActual|llamarApi\b|cookies\(/);
});

test("el token va en el cuerpo de las rutas Público (token) de la API, nunca en su URL", () => {
  expect(fuente).toContain("/api/v1/proveedor/pedido/${accion}");
  expect(fuente).toMatch(/body: JSON\.stringify\(cuerpo\)/);
  expect(fuente).not.toMatch(/pedido\/\$\{accion\}\?|\/pedido\/\$\{token\}/);
});

test("no se indexa: el enlace es privado del proveedor", () => {
  expect(fuente).toMatch(/robots: \{ index: false, follow: false \}/);
});
