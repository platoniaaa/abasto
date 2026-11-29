// Recorrido de la agenda propia de la reunión de puesta en marcha (01 RF-PLAT-074; decisión del fundador del 20-11-2026), con API y
// web levantadas. El fundador abre su agenda; un cliente contrata Premium y ve el recordatorio en todas las pantallas hasta que
// agenda; agenda, recibe la invitación .ics, cambia la hora y el fundador la ve en «Próximas reuniones» y la cancela con motivo.
// Un cliente Gratis no ve nada de la reunión.
// Uso: CANAL=msedge BASE=http://localhost:3060 node pruebas_e2e/recorrido_agenda_reunion.mjs
import { mkdirSync, readFileSync, readdirSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3010";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "agenda_reunion");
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

function correosDe(destinatario) {
  let archivos = [];
  try {
    archivos = readdirSync(BUZON).filter((n) => n.endsWith(".json"));
  } catch {
    return [];
  }
  return archivos
    .map((n) => JSON.parse(readFileSync(path.join(BUZON, n), "utf-8")))
    .filter((c) => c.destinatario === destinatario)
    .map((c) => ({ ...c, eml: readFileSync(path.join(BUZON, c.archivo), "utf-8") }));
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
  await pagina.fill("#nombre", "Dueña Agenda");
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

// 1. El fundador abre su agenda.
await entrar(fundador.correo, fundador.contrasena);
await pagina.waitForURL("**/plataforma**");
await pagina.goto(`${BASE}/plataforma/agenda`);
await pagina.fill("#ag-f", [1, 2, 3, 4, 5, 6, 7].map((d) => `${d} 08:00-20:00`).join("\n"));
await pagina.fill("#ag-a", "0");
await pagina.fill("#ag-c", "12");
await pagina.fill("#ag-v", "https://meet.example.test/abasto");
await clicConAviso("button:has-text('Guardar la agenda')");
await foto("01-agenda-fundador");
paso("el fundador guardó su disponibilidad");
await salir();

// 2. Un cliente Gratis no ve nada de la reunión.
const sello = Date.now();
await registrar(`Agenda Gratis ${sello}`, `agenda-gratis-${sello}@abasto.test`, `Prueba-larga-${sello}-g`);
await pagina.goto(`${BASE}/inicio`);
exigir(!(await pagina.$(".franja-reunion")), "Un cliente sin contratación ve el recordatorio de la reunión");
await pagina.goto(`${BASE}/plan/agendar`);
exigir(new URL(pagina.url()).pathname === "/plan", "Sin contratación, /plan/agendar debe volver a /plan");
paso("sin contratación no hay reunión");
await salir();

// 3. Contrata Premium: altiro a la agenda; si sale de ahí, el recordatorio lo sigue.
const correo = `agenda-${sello}@abasto.test`;
const empresa = `Agenda Premium ${sello}`;
await registrar(empresa, correo, `Prueba-larga-${sello}-p`);
await pagina.goto(`${BASE}/plan`);
await pagina.check("input[name=plan_codigo][value=pago]");
await clicConAviso("button:has-text('Contratar')");
exigir(new URL(pagina.url()).pathname === "/plan/agendar", "Después de contratar no llevó a la agenda");
await foto("02-agenda-horarios");
await pagina.goto(`${BASE}/inicio`);
exigir(((await pagina.textContent(".franja-reunion")) ?? "").includes("Agenda tu reunión de puesta en marcha"), "Sin recordatorio en /inicio");
await foto("03-recordatorio");
paso("contratado y con recordatorio en todas las pantallas");

// 4. Agenda, recibe la invitación .ics y el recordatorio desaparece.
await pagina.click(".franja-reunion a:has-text('Elegir horario')");
await pagina.waitForURL("**/plan/agendar");
await pagina.check("input[name=inicia_en] >> nth=3");
await clicConAviso("button:has-text('Agendar la reunión')");
const confirmada = (await pagina.textContent(".reunion-confirmada")) ?? "";
exigir(confirmada.includes("hora de Chile"), `Sin confirmación con fecha y hora: ${confirmada}`);
exigir((await texto()).includes("https://meet.example.test/abasto"), "La confirmación no muestra el enlace");
await foto("04-agendada");
const invitaciones = correosDe(correo).filter((c) => c.asunto.includes("quedó agendada"));
exigir(invitaciones.length === 1 && invitaciones[0].eml.includes("reunion-abasto.ics"), "Sin correo con la invitación .ics");
exigir(correosDe(fundador.correo).some((c) => c.asunto.includes("Nueva reunión de puesta en marcha")), "Sin aviso al fundador");
await pagina.goto(`${BASE}/inicio`);
exigir(!(await pagina.$(".franja-reunion")), "El recordatorio sigue después de agendar");
paso("agendada con invitación .ics al cliente y aviso al fundador");

// 5. Cambia la hora.
await pagina.goto(`${BASE}/plan/agendar`);
await pagina.check("input[name=inicia_en] >> nth=5");
await clicConAviso("button:has-text('Cambiar la hora')");
exigir(correosDe(correo).some((c) => c.asunto.includes("Cambiamos la hora")), "Sin correo de reprogramación");
await foto("05-reprogramada");
paso("hora cambiada con invitación actualizada");
await salir();

// 6. El fundador la ve en «Próximas reuniones» y la cancela con motivo; el cliente vuelve a tener el recordatorio.
await entrar(fundador.correo, fundador.contrasena);
await pagina.goto(`${BASE}/plataforma/agenda`);
exigir((await texto()).includes(empresa), "La reunión no aparece en Próximas reuniones");
await foto("06-proximas-reuniones");
const fila = pagina.locator("tr", { hasText: empresa });
await fila.locator("input[name=motivo]").fill("Se me cruzó otra reunión");
const antes = pagina.url();
await fila.locator("button:has-text('Cancelar')").click();
await pagina.waitForURL((u) => u.href !== antes && u.searchParams.has("ok"));
exigir(correosDe(correo).some((c) => c.asunto.includes("Se canceló")), "Sin correo de cancelación");
paso("el fundador la canceló con motivo y avisó al cliente");
await salir();
await entrar(correo, `Prueba-larga-${sello}-p`);
await pagina.goto(`${BASE}/inicio`);
exigir(!!(await pagina.$(".franja-reunion")), "Tras la cancelación no vuelve el recordatorio");
await foto("07-recordatorio-otra-vez");
paso("cancelada: el cliente debe agendar de nuevo");

await navegador.close();
console.log(errores.length ? `errores de página:\n${errores.join("\n")}` : "sin errores de página");
