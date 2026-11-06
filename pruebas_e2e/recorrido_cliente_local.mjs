// Recorrido de un cliente nuevo en un navegador real: registro, correo, empresa, arranque, carga, Inicio, sugerencias, orden y Abastin.
// Uso: BASE=http://localhost:3010 CAPTURAS=<carpeta> node pruebas_e2e/recorrido_cliente_local.mjs
import { mkdirSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3010";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas");
const CARPETA = "docs/datos_prueba/ferreteria_los_aromos";
const sello = Date.now();
const correo = `cliente-${sello}@ejemplo.cl`;
const clave = `Prueba-larga-${sello}-x`;

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch();
const pagina = await navegador.newPage({ viewport: { width: 1360, height: 900 } });
const errores = [];
pagina.on("console", (m) => { if (m.type() === "error") errores.push(m.text()); });
pagina.on("pageerror", (e) => errores.push(String(e)));
const foto = (nombre) => pagina.screenshot({ path: path.join(CAPTURAS, `${nombre}.png`), fullPage: true });
const paso = (t) => console.log(`ok: ${t}`);

await pagina.goto(`${BASE}/registro`);
await pagina.fill("#nombre", "Dueña Prueba");
await pagina.fill("#correo", correo);
await pagina.fill("#clave", clave);
await pagina.check("input[name=terminos]");
await foto("01-crear-cuenta");
await pagina.click("button[type=submit]");
await pagina.waitForURL("**/verificar-correo");
await foto("02-revisa-correo");
await pagina.click("text=Confirmar mi correo");
await pagina.waitForURL("**/entrar?verificado=1");
paso("correo verificado");
await pagina.fill("#correo", correo);
await pagina.fill("#clave", "clave-incorrecta-123456");
await pagina.click("button[type=submit]");
await pagina.waitForSelector(".error-campo");
await pagina.fill("#correo", correo);
await pagina.fill("#clave", clave);
await foto("03-entrar");
await pagina.click("button[type=submit]");
await pagina.waitForURL("**/crear-empresa");
await pagina.fill("#empresa", `Ferretería Los Aromos ${sello % 10000}`);
await pagina.click("button[type=submit]");
await pagina.waitForURL("**/arranque");
paso("empresa creada");

await foto("04-arranque");
for (let i = 0; i < 15; i++) {
  const salto = i >= 2 && i !== 14;
  if (salto) {
    await pagina.click("button:has-text('Saltar')");
    continue;
  }
  if (i === 0) {
    await pagina.fill("#nombre_fantasia", `Ferretería Los Aromos ${sello % 10000}`);
    await pagina.selectOption("#rubro", "ferreteria");
  } else if (i === 1) {
    await pagina.selectOption("#dolor_principal", "quiebres");
  } else {
    await pagina.selectOption("#nivel_servicio", "0.98");
  }
  await pagina.click("button:has-text('Confirmar')");
  await pagina.waitForTimeout(900);
}
await foto("05-arranque-fin");
await pagina.click("button:has-text('Subir mis datos')");
await pagina.waitForURL("**/datos");
paso("arranque terminado");

await pagina.setInputFiles("#archivo", ["1_proveedores", "2_productos", "3_ventas", "4_stock"].map((n) => `${CARPETA}/${n}.xlsx`));
await pagina.waitForSelector("button:has-text('Calcular y ver Inicio')", { timeout: 60000 });
await foto("06-carga");
await pagina.click("button:has-text('Calcular y ver Inicio')");
await pagina.waitForURL("**/inicio");
await pagina.waitForSelector(".luz");
await foto("07-inicio");
paso("carga y cálculo");

await pagina.click("a:has-text('Ver sugerencias')");
await pagina.waitForSelector("table");
await foto("08-sugerencias");
await pagina.click("table tbody a");
await pagina.waitForURL(/sugerencias\/[0-9a-f-]{36}/);
await pagina.waitForSelector("text=Cómo llegué");
await pagina.click("button:has-text('Ajustar')");
await foto("09-ajustar");
await pagina.selectOption("#motivo", "Falta de caja");
await pagina.click("button:has-text('Guardar ajuste')");
await pagina.waitForTimeout(1200);
await foto("10-detalle");
await pagina.click("button:has-text('Preguntar a Abastin')");
await pagina.click(".sugeridas button");
await pagina.waitForSelector(".panel-aba .aviso");
await foto("11-abastin-sin-clave");
const aviso = await pagina.textContent(".panel-aba .aviso");
if (!aviso.includes("ANTHROPIC_API_KEY")) throw new Error(`Aviso inesperado: ${aviso}`);
paso("Abastin avisa sin clave");
await pagina.click(".panel-aba header button");

await pagina.goto(`${BASE}/sugerencias`);
await pagina.click("button:has-text('Crear borradores de OC')");
await pagina.waitForURL("**/ordenes");
await foto("12-ordenes");
await pagina.click("table tbody a");
await pagina.waitForURL(/ordenes\/[0-9a-f-]{36}/);
await pagina.click("button:has-text('Marcar como enviada')");
await pagina.waitForTimeout(1500);
await foto("13-orden");
paso("orden enviada");

await pagina.goto(`${BASE}/indicadores`);
await foto("14-indicadores");
await pagina.goto(`${BASE}/configuracion`);
await pagina.fill("#nombre", "Sucursal Centro");
await pagina.click("button:has-text('Agregar')");
await pagina.waitForSelector("text=Sucursal creada").catch(() => {});
await pagina.fill("#correo", "invitada@abasto.test");
await pagina.click("button:has-text('Invitar')");
await pagina.waitForSelector("text=Invitación pendiente");
await foto("15-configuracion");
paso("sucursal e invitación");

await pagina.click("button:has-text('Cerrar sesión')");
await pagina.waitForURL("**/entrar");
await pagina.goto(`${BASE}/inicio`);
await pagina.waitForURL("**/entrar");
paso("salida real");
await pagina.setViewportSize({ width: 390, height: 800 });
await foto("16-entrar-movil");
await navegador.close();
console.log(errores.length ? `errores de consola:\n${errores.join("\n")}` : "sin errores de consola");
