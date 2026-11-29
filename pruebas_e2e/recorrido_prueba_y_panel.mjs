// Recorrido de la prueba de 30 días y del panel del fundador (decisión del fundador, 17-11-2026), con API y web ya levantadas.
// Registro con la prueba y su aviso de días, menú en el celular, prueba vencida en solo lectura, contratación del plan Premium (decisión del fundador, 18-11-2026),
// panel con el estado de la prueba, extensión, modo soporte autorizado por la empresa y activación del plan elegido.
// Uso: CANAL=msedge BASE=http://localhost:3010 node pruebas_e2e/recorrido_prueba_y_panel.mjs
// Vencer la prueba es preparación de la prueba, no una función: corre `infra/local/vencer_prueba.py` con el Python del repo.
// Pide la cuenta del fundador de `infra/seeds/fundador_local.py` (con la marca de `abasto-admin otorgar-super-admin`).
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3010";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "prueba");
const PYTHON = process.env.PYTHON ?? path.join(".venv", "Scripts", "python.exe");
const sello = Date.now();
const empresa = `Prueba Vencida ${sello}`;
const correo = `prueba-${sello}@ejemplo.cl`;
const clave = `Prueba-larga-${sello}-x`;
const fundador = JSON.parse(readFileSync(".local/credenciales_prueba.json", "utf-8"))["fundador@abasto.test"];
if (!fundador) throw new Error("Falta fundador@abasto.test en .local/credenciales_prueba.json (infra/seeds/fundador_local.py)");

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const errores = [];
const contexto = await navegador.newContext({ viewport: { width: 1360, height: 900 } });
const pagina = await contexto.newPage();
pagina.on("pageerror", (e) => errores.push(String(e)));
const foto = (n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const paso = (t) => console.log(`ok: ${t}`);
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const texto = async () => (await pagina.textContent("body")) ?? "";

// Tras una acción del panel la ficha vuelve con ?ok=…; si la URL ya traía un ok= anterior, esperar «**ok=*» se cumple
// al tiro y la comprobación lee la ficha vieja. Se espera una URL distinta de la de antes del clic.
async function clicConAviso(selector) {
  const antes = pagina.url();
  await pagina.click(selector);
  await pagina.waitForURL((u) => u.href !== antes && u.searchParams.has("ok"));
}
async function entrar(c, k) {
  await pagina.goto(`${BASE}/entrar`);
  await pagina.fill("#correo", c);
  await pagina.fill("#clave", k);
  await pagina.click("button[type=submit]");
  await pagina.waitForLoadState("networkidle");
}
async function salir() {
  await pagina.click("button:has-text('Cerrar sesión')");
  await pagina.waitForURL("**/entrar");
}

// Preparación, como en recorrido_contratacion.mjs: el fundador abre su agenda todos los días de 08:00 a 20:00, sin anticipación
// mínima, para que haya horarios libres al contratar (01 RF-PLAT-074).
await entrar(fundador.correo, fundador.contrasena);
await pagina.waitForURL("**/plataforma**");
await pagina.goto(`${BASE}/plataforma/agenda`);
await pagina.fill("#ag-f", [1, 2, 3, 4, 5, 6, 7].map((d) => `${d} 08:00-20:00`).join("\n"));
await pagina.fill("#ag-a", "0");
await pagina.fill("#ag-v", "https://meet.example.test/abasto");
await clicConAviso("button:has-text('Guardar la agenda')");
await salir();

// 1. Registro: la empresa parte en la prueba y ve los días que le quedan.
await pagina.goto(`${BASE}/`);
exigir((await texto()).includes("Gratis para siempre") && !(await texto()).includes("Prueba 30 días") && (await texto()).includes("Premium") && (await texto()).includes("Corporativo"), "Portada sin los tres planes (Gratis para siempre, Premium y Corporativo)");
await foto("01-portada-planes");
await pagina.goto(`${BASE}/registro`);
await pagina.fill("#nombre", "Dueño Prueba");
await pagina.fill("#correo", correo);
await pagina.fill("#clave", clave);
await pagina.check("input[name=terminos]");
await pagina.click("button[type=submit]");
await pagina.waitForURL("**/verificar-correo");
await pagina.click("text=Confirmar mi correo");
// El enlace deja la sesión abierta y sigue a «Tu negocio», en una sola pantalla.
await pagina.waitForURL("**/crear-empresa");
exigir((await pagina.textContent("main")).includes("gratis para siempre"), "El alta no dice que la cuenta es gratis para siempre");
await pagina.fill("#empresa", empresa);
await pagina.click("label.negocio-rubro:has-text('Ferretería')");
await pagina.click("button:has-text('Crear mi empresa')");
await pagina.waitForURL((u) => !u.pathname.endsWith("/crear-empresa"));
await pagina.goto(`${BASE}/inicio`);
await pagina.waitForSelector(".franja-prueba");
exigir(/quedan (30|29) días de prueba/.test(await texto()), `Aviso de días: ${await pagina.textContent(".franja-prueba")}`);
await foto("02-aviso-prueba");
paso("empresa nueva en prueba con aviso de días");

// 2. Menú lateral en el celular: al abrirlo se ve el menú, no solo el velo.
await pagina.setViewportSize({ width: 390, height: 800 });
await pagina.click(".btn-menu");
await pagina.waitForTimeout(400);
const caja = await pagina.locator("nav.lateral").boundingBox();
exigir(await pagina.locator("nav.lateral .menu a").first().isVisible(), "El menú abierto no se ve en el celular");
exigir(caja !== null && caja.x >= 0, "El menú quedó fuera de la pantalla");
await foto("03-menu-movil");
await pagina.click("button.velo", { position: { x: 360, y: 400 } });
await pagina.setViewportSize({ width: 1360, height: 900 });
paso("menú lateral visible en el celular");

// 3. La prueba vence: solo lectura y hay que elegir plan.
execFileSync(PYTHON, ["infra/local/vencer_prueba.py", empresa], { stdio: "inherit" });
await pagina.goto(`${BASE}/inicio`);
exigir((await texto()).includes("Tu prueba terminó"), "Sin aviso de prueba vencida");
await foto("04-prueba-vencida");
await pagina.goto(`${BASE}/configuracion`);
const formSucursal = pagina.locator("form:has(#tipo-suc)");
if (await formSucursal.count()) {
  await formSucursal.locator("input[type=text]").first().fill("Sucursal Bloqueada");
  await formSucursal.locator("button[type=submit]").click();
  await pagina.waitForLoadState("networkidle");
  exigir((await texto()).includes("Tu prueba de Abasto terminó"), "Con la prueba vencida se pudo cambiar un dato");
  await foto("05-solo-lectura");
}
paso("prueba vencida en solo lectura");
await pagina.goto(`${BASE}/plan`);
await pagina.check("input[name=plan_codigo][value=pago]");
exigir(!(await pagina.$("#fpm")), "/plan sigue pidiendo una fecha suelta de puesta en marcha");
await foto("06-elegir-plan");
await pagina.click("button:has-text('Contratar')");
// Después de contratar va altiro a la agenda propia (01 RF-PLAT-074.CA2): se elige el primer horario libre.
await pagina.waitForURL("**/plan/agendar**");
exigir((await texto()).includes("Contrataste el plan Premium"), "No quedó contratado el plan Premium");
await pagina.check("input[name=inicia_en] >> nth=0");
await clicConAviso("button:has-text('Agendar la reunión')");
exigir((await texto()).includes("Tu reunión quedó agendada"), "No quedó agendada la reunión");
await foto("07-plan-elegido");
paso("plan Premium contratado: solicitud con puesta en marcha");

// 4. Panel del fundador: estado de la prueba, extensión y pedido de acceso de soporte.
await salir();
await entrar(fundador.correo, fundador.contrasena);
await pagina.waitForURL("**/plataforma**");
await pagina.goto(`${BASE}/plataforma?q=${encodeURIComponent(empresa)}`);
exigir((await texto()).includes("Vencida el"), "El panel no muestra la prueba vencida");
await foto("08-panel-lista");
await pagina.click(`a:has-text("${empresa}")`);
await pagina.waitForSelector("#t-prueba");
await pagina.fill("#pd", "15");
await pagina.fill("#pm", "Prueba del recorrido");
await clicConAviso("button:has-text('Extender la prueba')");
exigir((await texto()).includes("Prueba extendida en 15 días") && /Vence el .*\(15 días\)/.test(await texto()), "La prueba no quedó extendida");
await foto("09-prueba-extendida");
paso("panel con estado de la prueba y extensión");
exigir((await texto()).includes("Premium"), "La solicitud no muestra el plan elegido");
await pagina.fill("#am", "Revisar la carga del recorrido de prueba");
await clicConAviso("button:has-text('Pedir acceso')");
const ficha = pagina.url().split("?")[0];
await salir();

// 5. La empresa autoriza el soporte y el fundador entra en modo soporte.
await entrar(correo, clave);
await pagina.goto(`${BASE}/plan`);
await pagina.click("button:has-text('Autorizar')");
await pagina.waitForURL("**/plan?ok=*");
await salir();
await entrar(fundador.correo, fundador.contrasena);
await pagina.goto(ficha);
await pagina.click("button:has-text('Entrar en modo soporte')");
await pagina.waitForSelector(".franja-soporte");
exigir((await pagina.textContent(".franja-soporte")).includes(empresa), "La franja de soporte no nombra la empresa");
await foto("10-modo-soporte");
await pagina.click(".franja-soporte button:has-text('Salir')");
await pagina.waitForURL("**/plataforma**");
paso("modo soporte con la franja fija");

// 6. El fundador agenda, integra y activa el plan elegido.
await pagina.goto(ficha);
await clicConAviso("button:has-text('Pasar a integrando')");
await pagina.fill("input[name=precio_acordado_clp]", "0");
await pagina.fill("form[aria-label='Activar el plan elegido'] input[name=motivo]", "Piloto del recorrido");
await clicConAviso("button:has-text('Activar el plan Premium')");
await foto("11-plan-activado");
exigir((await texto()).includes("Plan Premium"), `La ficha no quedó con el plan Premium: ${pagina.url()} ${(await pagina.textContent(".encabezado"))}`);
await foto("11-plan-activado");
paso("plan Premium activado desde el panel");
await salir();
await entrar(correo, clave);
await pagina.goto(`${BASE}/inicio`);
exigir((await pagina.locator(".franja-prueba").count()) === 0 && (await texto()).includes("Plan Premium"), "La empresa sigue en prueba");
await foto("12-empresa-con-plan");
paso("la empresa sale de la prueba con su plan");

await navegador.close();
console.log(errores.length ? `errores de página:\n${errores.join("\n")}` : "sin errores de página");
