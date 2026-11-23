// Recorrido de un traslado entre sucursales de punta a punta (decisión del fundador del 18-11-2026), con API, trabajador y web
// levantados (`infra/local/levantar_abasto.cmd`) y la siembra `infra.seeds.traslados_local` recién corrida:
// la Administradora calcula → a Norte le sobran y a la principal le faltan: se sugiere el traslado antes de comprar → arma y
// aprueba el traslado → la Encargada de Norte lo prepara, baja el documento en PDF y despacha un poco menos → la Encargada de la principal
// recibe en dos partes y lo da por terminado → los indicadores ya muestran la plata liberada y la venta perdida.
// Cada persona entra en su propio contexto del navegador desde /entrar-local.
// Uso: uv run --env-file .env python -m infra.seeds.traslados_local
//      CANAL=msedge BASE=http://localhost:3060 node pruebas_e2e/recorrido_traslados.mjs
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3060";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "traslados");
const EMPRESA = "Ferretería Red de Prueba";
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const paso = (t) => console.log(`ok: ${t}`);

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const errores = [];

async function entrarComo(quien) {
  const contexto = await navegador.newContext({ viewport: { width: 1360, height: 900 }, acceptDownloads: true });
  const pagina = await contexto.newPage();
  pagina.on("pageerror", (e) => errores.push(`${quien}: ${e}`));
  await pagina.goto(`${BASE}/entrar-local`);
  await pagina.getByRole("button", { name: `Entrar a ${EMPRESA} · ${quien}` }).click();
  await pagina.waitForURL("**/inicio", { timeout: 60000 });
  return pagina;
}
const foto = (pagina, n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const aviso = (pagina, t) => pagina.locator(".aviso.exito, .aviso.error", { hasText: t }).first().waitFor({ timeout: 60000 });
const sinError = async (pagina) => exigir((await pagina.locator(".aviso.error").count()) === 0, await pagina.locator(".aviso.error").first().textContent().catch(() => ""));

// 1. La Administradora calcula: el traslado aparece antes de la compra.
const ana = await entrarComo("Administradora");
await ana.goto(`${BASE}/sugerencias`);
await ana.getByRole("button", { name: /^(Calcular|Recalcular)$/ }).click();
await ana.waitForLoadState("networkidle");
await ana.goto(`${BASE}/traslados`);
const sugerido = ana.getByRole("region", { name: "Traslados sugeridos" }).locator("tr", { hasText: "Sucursal Norte" });
await sugerido.waitFor({ timeout: 30000 });
const q = Number((await sugerido.locator("td").nth(3).textContent()).replace(/\./g, ""));
exigir(q > 5, `El traslado sugerido es de ${q} u`);
exigir((await ana.locator("[data-indicador]", { hasText: "Faltan datos" }).count()) === 2, "Sin traslados despachados los indicadores deben decir que faltan datos");
await foto(ana, "01-sugerido");
paso(`el cálculo sugiere trasladar ${q} u de Norte a la principal; los indicadores dicen que faltan datos`);

// 2. Arma el traslado y lo aprueba.
await ana.getByRole("button", { name: /Armar traslados/ }).click();
await ana.waitForURL(/\/traslados\/[0-9a-f-]{36}/, { timeout: 30000 });
const urlTraslado = ana.url().split("?")[0];
const numero = (await ana.getByRole("heading", { level: 1 }).textContent()).match(/N° (\d+)/)?.[1];
exigir(numero, "No encuentro el número del traslado");
await ana.getByRole("button", { name: "Aprobar traslado" }).click();
await aviso(ana, "Aprobaste el traslado");
await sinError(ana);
await foto(ana, "02-aprobado");
paso(`traslado N° ${numero} armado y aprobado por la Administradora`);

// 3. La Encargada de la principal (destino) no puede prepararlo ni despacharlo.
const dora = await entrarComo("Encargada de la principal");
await dora.goto(urlTraslado);
await dora.getByRole("heading", { name: `Traslado N° ${numero}` }).waitFor();
exigir((await dora.getByRole("button", { name: "Empezar a preparar" }).count()) === 0, "El destino no debe poder preparar");
exigir((await dora.getByRole("button", { name: "Marcar como despachado" }).count()) === 0, "El destino no debe poder despachar");
paso("la Encargada del destino ve el traslado, sin acciones de despacho");

// 4. La Encargada de Norte (origen) prepara, baja el documento y despacha 35 de 39.
const elsa = await entrarComo("Encargada de Norte");
await elsa.goto(urlTraslado);
await elsa.getByRole("button", { name: "Empezar a preparar" }).click();
await aviso(elsa, "Quedó en preparación");
const [descarga] = await Promise.all([elsa.waitForEvent("download"), elsa.getByRole("link", { name: "Descargar documento de traslado" }).click()]);
const rutaPdf = path.join(CAPTURAS, descarga.suggestedFilename());
await descarga.saveAs(rutaPdf);
const pdf = readFileSync(rutaPdf, "latin1");
exigir(descarga.suggestedFilename() === `traslado_${numero}.pdf` && pdf.startsWith("%PDF-1.4"), "El documento no es el PDF del traslado");
exigir(pdf.includes(`Traslado interno N\xb0 ${numero}`) && pdf.includes("Sucursal Norte"), "El PDF no trae el número o el origen");
await elsa.locator('input[name^="enviado_"]').fill(String(q - 2));
await elsa.getByRole("button", { name: "Marcar como despachado" }).click();
await aviso(elsa, "Despachado");
await sinError(elsa);
await foto(elsa, "03-despachado");
paso(`la Encargada de Norte preparó, bajó ${descarga.suggestedFilename()} y despachó ${q - 2} u`);

// 5. La Encargada de la principal recibe 30 y después 3, dándolo por terminado.
await dora.goto(urlTraslado);
await dora.locator('input[name^="recibido_"]').fill(String(q - 5));
await dora.getByRole("button", { name: "Guardar recepción" }).click();
await aviso(dora, "Recibido en parte");
await dora.locator('input[name^="recibido_"]').fill("2");
await dora.locator('input[name="terminar"]').check();
await dora.getByRole("button", { name: "Guardar recepción" }).click();
await aviso(dora, "El traslado queda: Recibido");
await dora.getByText("Llegó con diferencia").waitFor();
await foto(dora, "04-recibido");
paso(`la Encargada de la principal recibió ${q - 5} y 2: queda recibido con diferencia`);

// 6. Los indicadores ya tienen datos: $33.000 liberados y 6 u de venta perdida evitada.
await ana.goto(`${BASE}/traslados`);
const plata = ana.locator('[data-indicador="plata_liberada"]');
const venta = ana.locator('[data-indicador="venta_perdida_evitada"]');
const esperada = `$${((q - 3) * 1000).toLocaleString("es-CL")}`;
exigir((await plata.textContent()).includes(esperada), `Plata liberada distinta: ${await plata.textContent()}`);
exigir(!(await venta.textContent()).includes("Faltan datos") && / u/.test(await venta.textContent()), `Venta perdida distinta: ${await venta.textContent()}`);
await foto(ana, "05-indicadores");
paso(`indicadores: ${esperada} de plata liberada; venta perdida: ${await venta.locator(".cifra").textContent()}`);

exigir(errores.length === 0, `Errores en la página: ${errores.join(" | ")}`);
await navegador.close();
console.log("Recorrido completo.");
