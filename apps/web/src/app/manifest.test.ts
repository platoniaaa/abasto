import { existsSync } from "node:fs";
import { join } from "node:path";

import sharp from "sharp";
import { expect, test } from "vitest";

import manifest from "./manifest";

const PUBLICO = join(__dirname, "..", "..", "public");

test("proto/pwa · el manifiesto es instalable: nombre, standalone, colores, inicio y accesos directos", () => {
  const m = manifest();
  expect(m.name).toBe("Abasto");
  expect(m.short_name).toBe("Abasto");
  expect(m.display).toBe("standalone");
  expect(m.theme_color).toBe("#0E5A74");
  expect(m.background_color).toBe("#0E5A74");
  expect(m.start_url?.startsWith("/inicio")).toBe(true);
  expect(m.scope).toBe("/");
  expect(m.id).toBeTruthy();
  expect(m.shortcuts?.map((s) => s.name)).toEqual(["Inicio", "Órdenes por aprobar"]);
  for (const s of m.shortcuts ?? []) expect(s.url.startsWith("/")).toBe(true);
});

test("proto/pwa · los íconos existen con el tamaño declarado, con maskable de 512 y apple-touch-icon de 180", async () => {
  const iconos = manifest().icons ?? [];
  expect(iconos.some((i) => i.purpose === "maskable" && i.sizes === "512x512")).toBe(true);
  expect(iconos.some((i) => i.purpose === "any" && i.sizes === "192x192")).toBe(true);
  for (const i of iconos) {
    const ruta = join(PUBLICO, i.src);
    expect(existsSync(ruta), i.src).toBe(true);
    const meta = await sharp(ruta).metadata();
    expect(`${meta.width}x${meta.height}`).toBe(i.sizes);
  }
  const apple = await sharp(join(PUBLICO, "iconos", "apple-touch-icon.png")).metadata();
  expect([apple.width, apple.height, apple.hasAlpha]).toEqual([180, 180, false]);
  // maskable: sin transparencia, de borde a borde
  expect((await sharp(join(PUBLICO, "iconos", "maskable-512.png")).metadata()).hasAlpha).toBe(false);
});
