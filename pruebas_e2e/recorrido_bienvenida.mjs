// Recorrido de la bienvenida con Abastín (/crear-empresa), con API, trabajador y web ya levantados. Datos sintéticos.
// 1) Conversación con teclado, a 360 px: nada se crea antes de «Sí, créala», corregir conserva lo escrito y quien ya tiene empresa va a Inicio.
// 2) Sin JavaScript: el formulario rechaza conservando lo escrito y después crea.
// 3) Invitaciones: la suya lleva directo a ella y tiene salida; la de otra persona, o una vieja, no desvía ni muestra nada.
// 4) Salir olvida la invitación y el plan elegido.
// 5) El plan elegido en la portada.
// Uso: BASE=http://localhost:3110 node pruebas_e2e/recorrido_bienvenida.mjs   (CANAL=msedge usa el navegador instalado; no usar 3010)
// Se corre con ABASTO_2FA_OBLIGATORIA=no: con la segunda clave obligatoria está recorrido_segunda_clave.mjs.
import { mkdirSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3110";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "bienvenida");
const sello = Date.now();
const clave = `Bienvenida-larga-${sello}-x`;
mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const errores = [];
const paso = (t) => console.log(`ok: ${t}`);
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const ruta = (p) => new URL(p.url()).pathname;

async function nueva(opciones = {}) {
  const contexto = await navegador.newContext({ viewport: { width: 1360, height: 900 }, reducedMotion: "reduce", ...opciones });
  const p = await contexto.newPage();
  p.on("pageerror", (e) => errores.push(String(e)));
  p.on("console", (m) => m.type() === "error" && errores.push(m.text()));
  return p;
}
async function foto(p, nombre) {
  exigir(await p.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth), `Desborde horizontal en ${nombre}`);
  await p.screenshot({ path: path.join(CAPTURAS, `${nombre}.png`), fullPage: true });
}
async function entrar(p, correo) {
  await p.goto(`${BASE}/entrar`);
  await p.fill("#correo", correo);
  await p.fill("#clave", clave);
  await p.click("form:has(#clave) button[type=submit]");
  await p.waitForURL((u) => u.pathname !== "/entrar");
}
/** Crea la cuenta y confirma su correo; no entra. */
async function cuenta(p, correo, nombre = "Ana Prueba", consulta = "") {
  await p.goto(`${BASE}/registro${consulta}`);
  await p.fill("#nombre", nombre);
  await p.fill("#correo", correo);
  await p.fill("#clave", clave);
  await p.check("input[name=terminos]");
  await p.click("form:has(#clave) button[type=submit]");
  await p.waitForURL("**/verificar-correo");
  await p.click("text=Confirmar mi correo");
  await p.waitForURL("**/entrar?verificado=1");
}
const conCookie = (p, token) => p.context().addCookies([{ name: "abasto_invitacion", value: token, url: BASE, httpOnly: true, sameSite: "Lax" }]);
const galleta = async (p, nombre) => (await p.context().cookies(BASE)).find((c) => c.name === nombre)?.value;

// 1. Conversación.
const duena = `duena-${sello}@ejemplo.cl`;
for (const [tamano, opciones] of [["escritorio", {}], ["360", { viewport: { width: 360, height: 740 } }]]) {
  const p = await nueva(opciones);
  const correo = tamano === "escritorio" ? duena : `movil-${sello}@ejemplo.cl`;
  await cuenta(p, correo);
  await entrar(p, correo);
  exigir(ruta(p) === "/crear-empresa", `Sin empresa debía llegar a la bienvenida: ${p.url()}`);
  exigir((await p.textContent("[role=log]")).includes("¡Hola, Ana!"), "El saludo no usa el nombre");
  await foto(p, `${tamano}-1-inicio`);
  await p.click("button:has-text('Me invitaron')");
  await foto(p, `${tamano}-2-me-invitaron`);
  await p.click("button:has-text('Volver')");
  await p.keyboard.press("Tab");
  await p.keyboard.press("Enter");
  exigir((await p.evaluate(() => document.activeElement.id)) === "nombre-empresa", "El foco no pasó al campo");
  await p.keyboard.type("a");
  await p.keyboard.press("Enter");
  await p.waitForSelector("#nombre-empresa-error");
  await p.fill("#nombre-empresa", "Ferretería Los Aromos");
  await p.keyboard.press("Enter");
  await p.waitForSelector("button:has-text('Sí, créala')");
  await p.keyboard.press("Enter"); // un Enter de más no la crea
  await p.waitForTimeout(400);
  exigir(ruta(p) === "/crear-empresa", "Un Enter de más creó la empresa");
  await foto(p, `${tamano}-3-confirmar`);
  await p.click("button:has-text('Corregir')");
  exigir((await p.inputValue("#nombre-empresa")) === "Ferretería Los Aromos", "Corregir perdió lo escrito");
  await p.keyboard.press("Enter");
  await p.click("summary:has-text('Prefiero un formulario')");
  await foto(p, `${tamano}-4-formulario`);
  await p.click("button:has-text('Sí, créala')");
  await p.waitForURL("**/arranque");
  await p.waitForSelector("text=El nombre ya lo tengo");
  exigir((await p.inputValue("#nombre_fantasia")) === "Ferretería Los Aromos", "OB01 no trae el nombre");
  await foto(p, `${tamano}-5-arranque`);
  await p.goto(`${BASE}/crear-empresa`);
  await p.waitForURL("**/inicio");
  await p.context().close();
}
paso("conversación con teclado, en escritorio y a 360 px");

// 2. Sin JavaScript.
{
  const p = await nueva({ javaScriptEnabled: false, viewport: { width: 360, height: 740 } });
  const correo = `sinjs-${sello}@ejemplo.cl`;
  await cuenta(p, correo);
  await entrar(p, correo);
  exigir(!(await p.isVisible("button:has-text('Registrar mi empresa')")), "Sin JavaScript se ofrecen botones que no hacen nada");
  await p.click("summary");
  await p.fill("#empresa", "  a  ");
  await p.click("button:has-text('Crear empresa')");
  await p.waitForSelector("details [role=alert]");
  exigir((await p.inputValue("#empresa")) === "  a  ", "El rechazo perdió lo escrito");
  await p.screenshot({ path: path.join(CAPTURAS, "sinjs-rechazo.png"), fullPage: true });
  await p.fill("#empresa", "Empresa Sin JS");
  await p.click("button:has-text('Crear empresa')");
  await p.waitForURL("**/arranque");
  await p.context().close();
  paso("sin JavaScript: rechazo conservando lo escrito y empresa creada");
}

// 3. Invitaciones: la dueña invita a una persona.
const invitado = `invitado-${sello}@abasto.test`; // el trabajador solo deja en el buzón los de @abasto.test
const pd = await nueva();
await entrar(pd, duena);
await pd.goto(`${BASE}/configuracion`);
await pd.fill("#correo", invitado);
await pd.selectOption("#funcion", "comprador");
await pd.click("button:has-text('Invitar')");
await pd.waitForSelector("text=Invitación pendiente");
let enlace = null;
for (let i = 0; i < 25 && !enlace; i++) {
  await pd.waitForTimeout(1000);
  await pd.reload();
  enlace = await pd.locator("a:has-text('enlace de la invitación')").getAttribute("href", { timeout: 1000 }).catch(() => null);
}
exigir(enlace, "El enlace de la invitación no llegó al buzón");
const token = new URL(enlace, BASE).pathname.split("/").pop();

// 3a. Quien ya tiene empresa y otra persona sin empresa, con la cookie de una invitación ajena o vieja en el navegador.
for (const ajeno of [token, "token-viejo-que-no-sirve"]) {
  const p = await nueva();
  await conCookie(p, ajeno);
  await entrar(p, duena);
  await p.goto(`${BASE}/entrar/continuar`);
  exigir(["/inicio", "/arranque"].includes(ruta(p)), `Con empresa y una invitación ajena quedó en ${p.url()}`);
  exigir((await galleta(p, "abasto_invitacion")) === undefined, "La invitación ajena no se olvidó");
  await p.context().close();
  // Al entrar por el formulario, la de otro correo se avisa una vez; la vieja, no.
  const q = await nueva();
  await conCookie(q, ajeno);
  await entrar(q, duena);
  await q.waitForLoadState("networkidle");
  const avisado = (await q.textContent("main")).includes("La invitación que abriste es para otro correo");
  exigir(avisado === (ajeno === token), `Aviso de otro correo: ${avisado} con ${ajeno === token ? "la de otra persona" : "una vieja"}`);
  if (avisado) {
    exigir(!(await q.textContent("main")).includes(invitado), "El aviso nombra el correo invitado");
    await foto(q, "escritorio-8-aviso-otro-correo");
    exigir(!q.url().includes("aviso="), "La dirección quedó con el aviso");
    await q.reload();
    exigir(!(await q.textContent("main")).includes("para otro correo"), "El aviso se repite al recargar");
  }
  await q.context().close();
}
const otra = `otra-${sello}@ejemplo.cl`;
const po = await nueva({ viewport: { width: 360, height: 740 } });
await cuenta(po, otra, "Olga Otra");
await conCookie(po, token);
await entrar(po, otra);
exigir(ruta(po) === "/crear-empresa", `Con una invitación ajena debía llegar a la bienvenida: ${po.url()}`);
exigir((await galleta(po, "abasto_invitacion")) === undefined, "La invitación ajena no se olvidó");
await po.goto(`${BASE}/invitacion/${token}`);
const neutro = await po.textContent("main");
exigir(neutro.includes("Esta invitación no es para esta cuenta"), "Falta el mensaje neutro");
exigir(!neutro.includes("Los Aromos") && !neutro.includes(invitado), "Se ve la empresa o el correo invitado desde otra cuenta");
await foto(po, "360-6-otra-cuenta");
await po.click("button:has-text('Seguir con mi cuenta')");
await po.waitForURL("**/crear-empresa");
await po.goto(`${BASE}/invitacion/token-viejo-que-no-sirve`);
await po.click("button:has-text('Seguir con mi cuenta')");
await po.waitForURL("**/crear-empresa");
paso("una invitación ajena o vieja no desvía, no se muestra y tiene salida");

// 4. Salir olvida lo del navegador.
await conCookie(po, token);
await po.context().addCookies([{ name: "abasto_plan_interes", value: "pago", url: BASE, httpOnly: true, sameSite: "Lax" }]);
await po.goto(`${BASE}/crear-empresa`);
await po.click("button:has-text('Salir o entrar con otra cuenta')");
await po.waitForURL("**/entrar");
exigir((await galleta(po, "abasto_invitacion")) === undefined && (await galleta(po, "abasto_plan_interes")) === undefined, "Salir dejó cookies de la persona");
paso("salir olvida la invitación y el plan elegido");

// 3b. La persona invitada: entra y va directo a su invitación; puede seguir sin unirse; y con el enlace se une.
const pi = await nueva();
await cuenta(pi, invitado, "Iván Invitado");
await conCookie(pi, token);
await entrar(pi, invitado);
exigir(ruta(pi) === `/invitacion/${token}`, `La invitada debía ir a su invitación: ${pi.url()}`);
await pi.goto(`${BASE}/crear-empresa`);
exigir(ruta(pi) === `/invitacion/${token}`, "La bienvenida no llevó a la invitación abierta");
await foto(pi, "escritorio-7-su-invitacion");
await pi.click("button:has-text('Ahora no, seguir sin unirme')");
await pi.waitForURL("**/crear-empresa");
await pi.waitForSelector("text=¡Hola, Iván!");
await pi.goto(`${BASE}/invitacion/${token}`);
await pi.click("button:has-text('Unirme a')");
await pi.waitForURL("**/inicio**");
paso("la invitación propia lleva a ella, tiene salida y se puede aceptar");

// 5. El plan elegido en la portada es de quien se registró con él: no lo hereda otra persona y, al crear la empresa, queda pedido.
{
  const p = await nueva();
  await cuenta(p, `otroplan-${sello}@ejemplo.cl`, "Olga Otra");
  const dueno = `conplan-${sello}@ejemplo.cl`;
  await cuenta(p, dueno, "Ana Plan", "?plan=pago");
  exigir((await galleta(p, "abasto_plan_interes"))?.startsWith("pago."), "El plan no quedó a nombre de quien se registró");
  await entrar(p, dueno);
  exigir((await p.textContent("main")).includes("te dejamos pedido el plan Premium"), "La bienvenida no recuerda el plan elegido");
  await p.click("button:has-text('Registrar mi empresa')");
  await p.fill("#nombre-empresa", "Ferretería Con Plan");
  await p.keyboard.press("Enter");
  await p.click("button:has-text('Sí, créala')");
  await p.waitForURL("**/arranque");
  exigir((await galleta(p, "abasto_plan_interes")) === undefined, "El plan no se pidió al crear la empresa");
  await p.context().close();
  const q = await nueva();
  await cuenta(q, `conplan2-${sello}@ejemplo.cl`, "Ana Plan", "?plan=pago");
  await entrar(q, `otroplan-${sello}@ejemplo.cl`);
  exigir((await galleta(q, "abasto_plan_interes")) === undefined, "Otra persona heredó el plan elegido");
  await q.context().close();
  paso("el plan elegido se pide para quien se registró con él y no lo hereda otra persona");
}

exigir(errores.length === 0, `Errores de la página: ${errores.join(" | ")}`);
console.log("RECORRIDO OK");
await navegador.close();
