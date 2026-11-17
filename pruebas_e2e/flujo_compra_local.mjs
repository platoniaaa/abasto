// Recorrido del prototipo en un navegador real, con API y web ya levantadas: `node pruebas_e2e/flujo_compra_local.mjs`.
// Por cada empresa ficticia: entra, sube las 4 planillas, calcula, ajusta, arma órdenes, baja Excel y PDF, y marca una como enviada.
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

import { chromium } from "playwright";

const WEB = process.env.WEB ?? "http://localhost:3000";
const EMPRESAS = [
  ["Ferretería Los Aromos de Prueba", "ferreteria_los_aromos"],
  ["Minimarket El Boldo de Prueba", "minimarket_el_boldo"],
  ["Repuestos Cordillera de Prueba", "repuestos_cordillera"],
];
const PLANILLAS = [
  ["1. Proveedores", "1_proveedores"],
  ["2. Productos", "2_productos"],
  ["3. Ventas", "3_ventas"],
  ["4. Stock", "4_stock"],
];

// Sin navegadores de Playwright descargados se puede usar el instalado: CANAL=msedge o CANAL=chrome.
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const salida = mkdtempSync(path.join(tmpdir(), "abasto-e2e-"));
for (const [nombre, carpeta] of EMPRESAS) {
  const contexto = await navegador.newContext({ acceptDownloads: true });
  const pagina = await contexto.newPage();
  await pagina.goto(`${WEB}/entrar-local`);
  await pagina.getByRole("button", { name: `Entrar a ${nombre}` }).click();
  await pagina.getByRole("heading", { name: `Datos de ${nombre}` }).waitFor();

  for (const [titulo, archivo] of PLANILLAS) {
    const tarjeta = pagina.locator("section", { hasText: titulo });
    await tarjeta.locator("input[type=file]").setInputFiles(`docs/datos_prueba/${carpeta}/${archivo}.xlsx`);
    await tarjeta.getByText(/Listo: \d+ filas guardadas/).waitFor();
  }
  const plantilla = pagina.waitForEvent("download");
  await pagina.getByRole("link", { name: "Descargar plantilla" }).first().click();
  console.log(nombre, "plantilla:", (await plantilla).suggestedFilename());

  await pagina.goto(`${WEB}/sugerencias`);
  await pagina.getByRole("button", { name: "Calcular" }).click();
  await pagina.getByRole("button", { name: "Armar órdenes de compra" }).waitFor();
  const filas = await pagina.locator("tbody tr").count();
  const riesgos = await pagina.locator(".sello--riesgo").count();
  const excesos = await pagina.locator(".sello--exceso").count();
  console.log(nombre, { filas, riesgos, excesos }, await pagina.getByText("Total a comprar").innerText());

  const primera = pagina.locator("tbody tr").first();
  await primera.locator("summary").click();
  console.log("  explicación:", (await primera.locator("ol").innerText()).split("\n").length, "pasos");
  await primera.locator("input[name=cantidad]").fill("500");
  await primera.locator("input[name=motivo]").fill("Prueba de ajuste");
  await primera.getByRole("button", { name: "Ajustar" }).click();
  await pagina.getByText("Ajuste: Prueba de ajuste").waitFor();

  await pagina.getByRole("button", { name: "Armar órdenes de compra" }).click();
  await pagina.getByRole("heading", { name: "Órdenes de compra" }).waitFor();
  console.log("  órdenes:", await pagina.locator("tbody tr").count());
  await pagina.locator("tbody a").first().click();
  await pagina.getByRole("button", { name: "Marcar como enviada" }).waitFor();
  for (const enlace of ["Descargar Excel", "Descargar PDF"]) {
    const espera = pagina.waitForEvent("download");
    await pagina.getByRole("link", { name: enlace }).click();
    const bajada = await espera;
    const ruta = path.join(salida, `${carpeta}_${bajada.suggestedFilename()}`);
    await bajada.saveAs(ruta);
    console.log("  bajó", ruta, readFileSync(ruta).length, "bytes");
  }
  await pagina.getByRole("button", { name: "Marcar como enviada" }).click();
  await pagina.getByText("Enviada", { exact: true }).waitFor();
  writeFileSync(path.join(salida, `${carpeta}.png`), await pagina.screenshot({ fullPage: true }));
  await contexto.close();
}
await navegador.close();
console.log("Recorrido completo. Archivos en", salida);
