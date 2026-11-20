import { mkdtemp, readdir } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, expect, test, vi } from "vitest";

import { enviarCorreoDeCuenta, leerConfiguracionCorreo } from "../correo";
import { correosDelBuzon, ultimoEnlaceDelBuzon } from "./buzon_local";
import { correoDeVerificacion } from "./correo_auth";

vi.mock("next/navigation", () => ({ notFound: () => { throw new Error("NEXT_NOT_FOUND"); } }));

afterEach(() => vi.unstubAllEnvs());

test("en local el buzón guarda la verificación de un correo real y se lee el último enlace", async () => {
  const carpeta = await mkdtemp(join(tmpdir(), "buzon-"));
  const entorno = { ABASTO_AMBIENTE: "local", ABASTO_BUZON_DIR: carpeta };
  const config = leerConfiguracionCorreo(entorno);
  await enviarCorreoDeCuenta(correoDeVerificacion({ email: "ana@gmail.com", name: "Ana" }, "http://localhost:3010/v?token=1", 24), config);
  await new Promise((r) => setTimeout(r, 5));
  await enviarCorreoDeCuenta(correoDeVerificacion({ email: "Ana@Gmail.com", name: "Ana" }, "http://localhost:3010/v?token=2", 24), config);
  expect(await ultimoEnlaceDelBuzon("ANA@gmail.com ", "verificacion", entorno)).toBe("http://localhost:3010/v?token=2");
  expect(await ultimoEnlaceDelBuzon("otro@gmail.com", "verificacion", entorno)).toBeNull();
  expect((await correosDelBuzon(10, entorno)).length).toBe(2);
});

test("fuera de local no se lee el buzón ni se escribe un correo fuera de la lista", async () => {
  const carpeta = await mkdtemp(join(tmpdir(), "buzon-"));
  for (const ambiente of ["ci", "pruebas", "produccion"]) {
    const entorno = { ABASTO_AMBIENTE: ambiente, ABASTO_BUZON_DIR: carpeta, CORREO_CLAVE_WEB: "x" };
    expect(await correosDelBuzon(10, entorno)).toEqual([]);
    expect(await ultimoEnlaceDelBuzon("ana@gmail.com", "verificacion", entorno)).toBeNull();
  }
  const ci = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "ci", ABASTO_BUZON_DIR: carpeta });
  expect((await enviarCorreoDeCuenta(correoDeVerificacion({ email: "ana@gmail.com", name: "Ana" }, "http://x/v", 24), ci)).estado).toBe("suprimido_en_pruebas");
  expect(await readdir(carpeta)).toEqual([]);
});

test("/dev/correos no existe fuera de local", async () => {
  const { default: Pagina } = await import("../../app/dev/correos/page");
  for (const ambiente of ["ci", "pruebas", "produccion", ""]) {
    vi.stubEnv("ABASTO_AMBIENTE", ambiente);
    await expect(Pagina()).rejects.toThrow("NEXT_NOT_FOUND");
  }
  vi.stubEnv("ABASTO_AMBIENTE", "local");
  vi.stubEnv("ABASTO_BUZON_DIR", await mkdtemp(join(tmpdir(), "buzon-")));
  await expect(Pagina()).resolves.toBeTruthy();
});
