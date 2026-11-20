// Recorrido del asistente de integraciones (02 RF-DAT-200 a RF-DAT-204) de punta a punta con el conector Bsale simulado: en
// `local` la API responde con las grabaciones sintéticas de `apps/api/src/abasto_api/conectores/simulaciones/` y nada sale a internet.
// La Administradora de una empresa Premium elige Bsale → pega un token sintético → prueba la conexión → mapea las sucursales →
// primera sincronización → revisa la bitácora → pausa. Después el fundador ve el estado del conector en /plataforma/empresas/[id].
// Una empresa en plan Gratis ve el aviso de que la función es de Premium y Corporativo.
// Uso: con API, trabajador y web levantados (`infra/local/levantar_abasto_3030.cmd`) y las siembras `infra.seeds.prototipo`,
//      `infra.seeds.traslados_local` y `infra.seeds.fundador_local` corridas:
//      CANAL=msedge BASE=http://localhost:3030 node pruebas_e2e/recorrido_integraciones.mjs
// Es repetible: si la empresa ya tiene Bsale conectado, el recorrido lo elimina desde la pantalla antes de empezar.
// La sincronización trae stock y ventas simulados a Ferretería Red de Prueba, la misma de recorrido_traslados.mjs: antes de ese
// recorrido corre otra vez `infra.seeds.traslados_local`, o el cálculo ya no sugiere el traslado de Norte.
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3030";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "integraciones");
const EMPRESA = process.env.EMPRESA ?? "Ferretería Red de Prueba";
const ADMIN = `${EMPRESA} · Administradora`;
const SIN_PLAN = process.env.EMPRESA_SIN_PLAN ?? "Minimarket El Boldo de Prueba";
const cuentas = JSON.parse(readFileSync(".local/credenciales_prueba.json", "utf-8"));
const empresaId = Object.values(cuentas).find((c) => c.empresa === ADMIN)?.empresa_id;
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const paso = (t) => console.log(`ok: ${t}`);
exigir(empresaId, `Falta «${ADMIN}» en .local/credenciales_prueba.json (infra/seeds/traslados_local.py)`);

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const errores = [];

async function entrarComo(etiqueta) {
  const contexto = await navegador.newContext({ viewport: { width: 1360, height: 900 } });
  const pagina = await contexto.newPage();
  pagina.on("pageerror", (e) => errores.push(`${etiqueta}: ${e}`));
  await pagina.goto(`${BASE}/entrar-local`);
  await pagina.getByRole("button", { name: `Entrar a ${etiqueta}`, exact: true }).click();
  await pagina.waitForURL((u) => !u.pathname.startsWith("/entrar-local"), { timeout: 60000 });
  return pagina;
}
const foto = (pagina, n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const sinError = async (pagina) => {
  const n = await pagina.locator(".aviso.error").count();
  exigir(n === 0, `Aviso de error: ${await pagina.locator(".aviso.error").first().textContent().catch(() => "")}`);
};
// Las acciones vuelven con ?ok=… o ?error=…: se espera una URL distinta de la de antes del clic.
async function clicYVolver(pagina, boton) {
  const antes = pagina.url();
  await boton.click();
  await pagina.waitForURL((u) => u.href !== antes && (u.searchParams.has("ok") || u.searchParams.has("error") || u.searchParams.get("paso") === "mapear"), {
    timeout: 60000,
  });
  await pagina.waitForLoadState("networkidle");
}
const chipConector = (pagina) => pagina.locator("#t-con .chip");

// 0. Una empresa sin la función ve el aviso del plan, no el asistente.
{
  const boldo = await entrarComo(SIN_PLAN);
  await boldo.goto(`${BASE}/configuracion/integraciones`);
  await boldo.getByText("parte de los planes Premium y Corporativo").waitFor({ timeout: 30000 });
  exigir((await boldo.getByRole("heading", { name: "Conectar un sistema" }).count()) === 0, "Sin la función no debe verse el asistente");
  await foto(boldo, "00-sin-plan");
  await boldo.context().close();
  paso(`${SIN_PLAN} (sin la función) ve el aviso de Premium y Corporativo`);
}

const ana = await entrarComo(ADMIN);
await ana.goto(`${BASE}/configuracion/integraciones`);
await ana.getByRole("heading", { name: "Conectar un sistema" }).waitFor({ timeout: 30000 });

// Repetible: si quedó un Bsale de una corrida anterior, se elimina desde la misma pantalla.
const previo = ana.getByRole("region", { name: "Conectados" }).getByRole("link", { name: "Bsale" });
if (await previo.count()) {
  await previo.first().click();
  await ana.waitForURL(/[?&]id=/);
  await ana.getByText("Eliminar conector").click();
  await clicYVolver(ana, ana.getByRole("button", { name: "Eliminar", exact: true }));
  await ana.getByText("Conector eliminado").waitFor();
  paso("eliminé el Bsale de una corrida anterior");
}

// 1. Elegir el sistema.
exigir((await ana.locator(".pasos-asistente [aria-current=step]").textContent())?.includes("Elegir el sistema"), "El paso 1 no está marcado");
const tarjeta = ana.locator(".tarjeta-conector", { has: ana.getByRole("heading", { name: "Bsale", exact: true }) });
await foto(ana, "01-elegir");
await tarjeta.getByRole("link", { name: "Conectar" }).click();
await ana.waitForURL(/nuevo=bsale/);
await ana.getByRole("heading", { name: "Conectar Bsale" }).waitFor();
exigir((await ana.locator(".pasos-asistente [aria-current=step]").textContent())?.includes("Pegar credenciales"), "El paso 2 no está marcado");
paso("paso 1: elegí Bsale");

// 2. Pegar credenciales (sintéticas: el cliente simulado no las manda a ninguna parte).
const token = ana.getByLabel("Access token de Bsale");
exigir((await token.getAttribute("type")) === "password", "El token debe ir en un campo oculto");
await token.fill(`token-sintetico-${Date.now()}`);
await ana.getByLabel("Días de ventas a traer la primera vez").fill("30");
await foto(ana, "02-credenciales");
await clicYVolver(ana, ana.getByRole("button", { name: "Guardar y probar la conexión" }));
exigir(!ana.url().includes("cred_") && !ana.url().includes("token-sintetico"), "La credencial quedó en la URL");
await sinError(ana);
paso("paso 2: pegué el token y se guardó (no viaja en la URL)");

// 3. Probar y mapear sucursales.
await ana.getByRole("heading", { name: /^Conexión lista/ }).waitFor({ timeout: 30000 });
exigir((await ana.locator(".pasos-asistente [aria-current=step]").textContent())?.includes("Probar y mapear"), "El paso 3 no está marcado");
const norte = ana.getByLabel(/Sucursal Norte/);
const matriz = ana.getByLabel(/Casa Matriz/);
exigir((await norte.inputValue()) === "N1", `«Sucursal Norte» debió proponerse como N1 y vino «${await norte.inputValue()}»`);
await matriz.selectOption("principal");
await ana.getByLabel("Cada cuánto sincronizar").selectOption({ index: 0 });
await foto(ana, "03-mapear");
paso("paso 3: la prueba de conexión trajo las sucursales; Norte venía propuesta y Casa Matriz va a la principal");

// 4. Primera sincronización.
await clicYVolver(ana, ana.getByRole("button", { name: "Guardar y hacer la primera sincronización" }));
await sinError(ana);
await ana.locator(".aviso.exito", { hasText: "Sincronización lista" }).waitFor();
const estado = (await chipConector(ana).textContent())?.trim();
exigir(estado === "Conectado" || estado === "Con avisos", `Después de sincronizar el estado es «${estado}»`);
const mapeadas = ana.locator(".fila-dato:not(.bitacora)", { hasText: "Sucursales mapeadas" });
exigir((await mapeadas.textContent())?.includes("2"), `Sucursales mapeadas: ${await mapeadas.textContent()}`);
await foto(ana, "04-sincronizado");
paso(`paso 4: primera sincronización lista; el conector queda «${estado}» con 2 sucursales mapeadas`);

// 5. La bitácora.
const bitacora = ana.getByRole("region", { name: "Bitácora" });
const manual = bitacora.locator("li", { hasText: "A mano" }).first();
await manual.waitFor();
const resultado = (await manual.locator(".chip").textContent())?.trim();
exigir(resultado === "Bien" || resultado === "Con avisos", `La sincronización manual quedó «${resultado}»`);
await manual.locator("summary").click();
const detalle = (await manual.textContent()) ?? "";
for (const t of ["Productos", "Stock"]) exigir(detalle.includes(`${t}:`), `La bitácora no detalla ${t}: ${detalle}`);
exigir(/\d+ leídas, \d+ guardadas/.test(detalle), `La bitácora no dice cuántas filas leyó y guardó: ${detalle}`);
await foto(ana, "05-bitacora");
paso(`bitácora: la sincronización a mano quedó «${resultado}» con el detalle por tipo de dato`);

// 6. Pausar.
await clicYVolver(ana, ana.getByRole("button", { name: "Pausar" }));
await ana.locator(".aviso.exito", { hasText: "Conector pausado" }).waitFor();
exigir((await chipConector(ana).textContent())?.trim() === "Pausado", "El chip no dice Pausado");
exigir((await ana.locator(".fila-dato:not(.bitacora)", { hasText: "Próxima" }).textContent())?.includes("Pausado"), "La próxima sincronización no dice Pausado");
exigir((await ana.getByRole("button", { name: "Activar" }).count()) === 1, "Pausado debe ofrecer Activar");
await foto(ana, "06-pausado");
paso("pausé el conector: queda «Pausado» y ofrece Activar");

// 7. El fundador ve el estado del conector en la ficha de la empresa.
const fundador = await entrarComo("Panel del fundador");
await fundador.goto(`${BASE}/plataforma/empresas/${empresaId}`);
const integracion = fundador.getByRole("region", { name: "Integración del sistema de ventas" });
await integracion.waitFor({ timeout: 30000 });
const fila = integracion.locator("li", { hasText: "Bsale" });
await fila.waitFor();
const textoFila = (await fila.textContent()) ?? "";
exigir((await fila.locator(".chip").textContent())?.trim() === "Pausado", `El fundador ve el conector como: ${textoFila}`);
exigir(textoFila.includes("2 sucursales mapeadas"), `El fundador no ve las sucursales mapeadas: ${textoFila}`);
exigir(!textoFila.includes("token-sintetico"), "El fundador ve la credencial");
await foto(fundador, "07-fundador");
paso("el fundador ve Bsale «Pausado» con 2 sucursales mapeadas en la ficha de la empresa");

await navegador.close();
exigir(errores.length === 0, `Errores de página: ${errores.join(" | ")}`);
console.log(`Recorrido de integraciones completo. Capturas en ${CAPTURAS}`);
