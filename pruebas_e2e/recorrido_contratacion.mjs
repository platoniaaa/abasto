// Recorrido de la contratación directa (01 RF-PLAT-073.CA4; decisiones del fundador del 18-11-2026), con API y web levantadas.
// Premium con la prueba vencida y contrato anual; Corporativo con la prueba vigente y mes a mes. En los dos: precio visible al
// vencer la prueba y en /plan, «Contratar» con fecha de puesta en marcha, el fundador integra y activa, y los correos al
// fundador y al cliente caen en el buzón local. Al final el fundador baja el Corporativo a Premium, suspende y reactiva.
// Uso: CANAL=msedge BASE=http://localhost:3010 node pruebas_e2e/recorrido_contratacion.mjs
// Vencer la prueba es preparación (`infra/local/vencer_prueba.py`); el buzón es `ABASTO_BUZON_DIR` (del entorno o de `.env`).
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, readdirSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3010";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "contratacion");
const PYTHON = process.env.PYTHON ?? path.join(".venv", "Scripts", "python.exe");
const delEnv = (readFileSync(".env", "utf-8").match(/^ABASTO_BUZON_DIR=(.*)$/m)?.[1] ?? "").trim().replace(/^"|"$/g, "");
const BUZON = process.env.ABASTO_BUZON_DIR ?? (delEnv || ".buzon");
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
async function abrirAgenda() {
  await pagina.goto(`${BASE}/plataforma/agenda`);
  await pagina.fill("#ag-f", [1, 2, 3, 4, 5, 6, 7].map((d) => `${d} 08:00-20:00`).join("\n"));
  await pagina.fill("#ag-a", "0");
  await pagina.fill("#ag-v", "https://meet.example.test/abasto");
  await clicConAviso("button:has-text('Guardar la agenda')");
}

function correosDe(destinatario) {
  let archivos = [];
  try {
    archivos = readdirSync(BUZON).filter((n) => n.endsWith(".json"));
  } catch {
    return [];
  }
  return archivos
    .map((n) => JSON.parse(readFileSync(path.join(BUZON, n), "utf-8")))
    .filter((c) => c.tipo === "contratacion" && c.destinatario === destinatario);
}

async function clicConAviso(selector) {
  const antes = pagina.url();
  await pagina.click(selector);
  await pagina.waitForURL((u) => u.href !== antes && (u.searchParams.has("ok") || u.searchParams.has("error")));
  exigir(!new URL(pagina.url()).searchParams.has("error"), `Error tras ${selector}: ${new URL(pagina.url()).searchParams.get("error")}`);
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
async function registrar(nombreEmpresa, correo, clave) {
  await pagina.goto(`${BASE}/registro`);
  await pagina.fill("#nombre", "Dueña Contrata");
  await pagina.fill("#correo", correo);
  await pagina.fill("#clave", clave);
  await pagina.check("input[name=terminos]");
  await pagina.click("button[type=submit]");
  await pagina.waitForURL("**/verificar-correo");
  await pagina.click("text=Confirmar mi correo");
  // El enlace deja la sesión abierta y sigue a «Tu negocio», en una sola pantalla.
  await pagina.waitForURL("**/crear-empresa");
  await pagina.fill("#empresa", nombreEmpresa);
  await pagina.click("label.negocio-rubro:has-text('Ferretería')");
  await pagina.click("button:has-text('Crear mi empresa')");
  await pagina.waitForURL((u) => !u.pathname.endsWith("/crear-empresa"));
}

// Preparación: el fundador abre su agenda todos los días de 08:00 a 20:00, sin anticipación mínima.
await entrar(fundador.correo, fundador.contrasena);
await pagina.waitForURL("**/plataforma**");
await abrirAgenda();
await salir();

// 0. Portada: Gratis (prueba), Premium y Corporativo, sin «1 sucursal».
await pagina.goto(`${BASE}/`);
const portada = await texto();
exigir(portada.includes("Premium") && portada.includes("Corporativo") && !portada.includes("/registro?plan=una_sucursal"), "Portada sin Premium y Corporativo");
exigir(portada.includes("UF al mes más IVA"), "La portada no muestra el precio de Premium");
await foto("00-portada");
paso("portada con Premium y Corporativo");

const casos = [
  { plan: "pago", nombre: "Premium", periodicidad: "anual", vencer: true },
  { plan: "corporativo", nombre: "Corporativo", periodicidad: "mensual", vencer: false },
];
const fichas = {};
for (const caso of casos) {
  const sello = `${Date.now()}${caso.plan}`;
  const empresa = `Contrata ${caso.nombre} ${sello}`;
  const correo = `contrata-${sello}@abasto.test`;
  const clave = `Prueba-larga-${sello}-x`;
  await registrar(empresa, correo, clave);
  if (caso.vencer) {
    execFileSync(PYTHON, ["infra/local/vencer_prueba.py", empresa], { stdio: "inherit" });
    await pagina.goto(`${BASE}/inicio`);
    const aviso = (await pagina.textContent(".franja-prueba")) ?? "";
    exigir(aviso.includes("Tu prueba terminó") && aviso.includes("Premium:") && aviso.includes("UF/mes"), `Aviso de fin de prueba sin precio: ${aviso}`);
    await foto(`${caso.plan}-01-prueba-vencida`);
    paso(`${caso.nombre}: precio visible al vencer la prueba`);
  }
  await pagina.goto(`${BASE}/plan`);
  const plan = await texto();
  exigir(plan.includes("Premium") && plan.includes("Corporativo") && !plan.includes("1 sucursal ·"), "/plan no ofrece Premium y Corporativo");
  exigir(plan.includes("UF/mes + IVA") || plan.includes("A conversar"), "/plan sin precios");
  await pagina.check(`input[name=plan_codigo][value=${caso.plan}]`);
  await pagina.check(`input[name=periodicidad][value=${caso.periodicidad}]`);
  exigir(!(await pagina.$("#fpm")), "/plan sigue pidiendo una fecha suelta de puesta en marcha");
  await foto(`${caso.plan}-02-contratar`);
  await clicConAviso("button:has-text('Contratar')");
  // Altiro a la agenda propia (01 RF-PLAT-074.CA2): elegir el primer horario libre.
  exigir(new URL(pagina.url()).pathname === "/plan/agendar", `Después de contratar no llevó a la agenda: ${pagina.url()}`);
  exigir((await texto()).includes(`Contrataste el plan ${caso.nombre}`), `No quedó contratado ${caso.nombre}`);
  await pagina.check("input[name=inicia_en] >> nth=0");
  await clicConAviso("button:has-text('Agendar la reunión')");
  exigir((await texto()).includes("Tu reunión quedó agendada"), "No quedó agendada la reunión");
  await pagina.goto(`${BASE}/plan`);
  exigir((await texto()).includes("Tu reunión de puesta en marcha con Abasto es el"), "/plan no muestra la reunión agendada");
  await foto(`${caso.plan}-03-contratado`);
  exigir(correosDe(correo).length >= 1, `Sin correo al cliente en ${BUZON}`);
  paso(`${caso.nombre}: contratado con puesta en marcha y correo al cliente`);
  await salir();

  // El fundador integra y activa.
  await entrar(fundador.correo, fundador.contrasena);
  await pagina.waitForURL("**/plataforma**");
  await pagina.goto(`${BASE}/plataforma?q=${encodeURIComponent(empresa)}`);
  await pagina.click(`a:has-text("${empresa}")`);
  await pagina.waitForSelector("#t-plan");
  exigir((await texto()).includes(caso.periodicidad === "anual" ? "Anual" : "Mensual"), "La ficha no muestra la periodicidad");
  if (caso.plan === "corporativo") exigir((await texto()).includes("portales B2B"), "Corporativo sin la nota de portales");
  await clicConAviso("button:has-text('Pasar a integrando')");
  await pagina.fill("input[name=precio_acordado_clp]", "150000");
  await pagina.selectOption("form[aria-label='Activar el plan elegido'] select[name=forma_cobro]", "factura");
  await clicConAviso(`button:has-text('Activar el plan ${caso.nombre}')`);
  exigir((await pagina.textContent(".encabezado"))?.includes(`Plan ${caso.nombre}`), `La ficha no quedó en ${caso.nombre}`);
  await foto(`${caso.plan}-04-activado`);
  fichas[caso.plan] = { url: pagina.url().split("?")[0], correo, clave };
  exigir(correosDe(correo).some((c) => c.asunto.includes("Tu plan de Abasto está activo")), "Sin correo de activación al cliente");
  exigir(correosDe(fundador.correo).length >= 1, "Sin correos al fundador");
  paso(`${caso.nombre}: integrado y activado, correos al fundador y al cliente`);
  await salir();
}

// Panel: bajar el Corporativo a Premium, suspender y reactivar.
const corpo = fichas.corporativo;
await entrar(fundador.correo, fundador.contrasena);
await pagina.goto(corpo.url);
await pagina.selectOption("#cp-plan", "pago");
await pagina.fill("#cp-mo", "Pidió bajar a Premium");
await clicConAviso("button:has-text('Guardar plan y condiciones')");
exigir((await pagina.textContent(".encabezado"))?.includes("Plan Premium"), "No bajó a Premium");
await pagina.selectOption("#su-m", "falta_de_pago");
await clicConAviso("button:has-text('Suspender la empresa')");
exigir((await texto()).includes("Reactivar la empresa"), "No quedó suspendida");
await foto("panel-01-suspendida");
await salir();
await entrar(corpo.correo, corpo.clave);
exigir(!(await texto()).includes("Plan y soporte") || (await texto()).includes("suspendida"), "La empresa suspendida sigue entrando normal");
await foto("panel-02-cliente-suspendido");
await pagina.goto(`${BASE}/entrar`);
await pagina.context().clearCookies();
await entrar(fundador.correo, fundador.contrasena);
await pagina.goto(corpo.url);
await clicConAviso("button:has-text('Reactivar la empresa')");
exigir((await texto()).includes("Suspender la empresa"), "No quedó reactivada");
await foto("panel-03-reactivada");
exigir(correosDe(corpo.correo).some((c) => c.asunto.includes("Suspendimos")), "Sin correo de suspensión");
paso("panel: bajar de plan, suspender y reactivar, con correos");

await navegador.close();
console.log(errores.length ? `errores de página:\n${errores.join("\n")}` : "sin errores de página");
