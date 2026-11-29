// Recorrido de la segunda clave (2FA TOTP, B10), con API y web ya levantadas y la web arrancada con ABASTO_2FA_OBLIGATORIA=si.
// Un dueño nuevo crea su empresa y queda obligado a activar la segunda clave; la activa con un código calculado aquí (RFC 6238, el
// mismo algoritmo de Google Authenticator); al volver a entrar se le pide el código; un código malo no entra; un código de
// respaldo sí, y no sirve dos veces.
// Uso: BASE=http://localhost:3090 node pruebas_e2e/recorrido_segunda_clave.mjs   (no usar 3010: es la del fundador)
import { createHmac } from "node:crypto";
import { mkdirSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3090";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "segunda-clave");
const sello = Date.now();
const correo = `dos-claves-${sello}@abasto.test`;
const clave = `Dos-claves-larga-${sello}-x`;

/** RFC 4648 base32 → bytes. */
function deBase32(texto) {
  const alfabeto = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = "";
  for (const c of texto.replace(/[\s=]/g, "").toUpperCase()) bits += alfabeto.indexOf(c).toString(2).padStart(5, "0");
  return Buffer.from((bits.match(/.{8}/g) ?? []).map((b) => parseInt(b, 2)));
}

/** RFC 6238: TOTP de 6 dígitos y 30 s con HMAC-SHA1. */
function totp(secreto, instante = Date.now()) {
  const contador = Buffer.alloc(8);
  contador.writeBigUInt64BE(BigInt(Math.floor(instante / 1000 / 30)));
  const hmac = createHmac("sha1", deBase32(secreto)).update(contador).digest();
  const corte = hmac[hmac.length - 1] & 0xf;
  return String((hmac.readUInt32BE(corte) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const errores = [];
const contexto = await navegador.newContext({ viewport: { width: 1280, height: 900 } });
const pagina = await contexto.newPage();
pagina.on("pageerror", (e) => errores.push(String(e)));
const foto = (n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const paso = (t) => console.log(`ok: ${t}`);
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const texto = async () => (await pagina.textContent("body")) ?? "";

async function entrar() {
  await pagina.goto(`${BASE}/entrar`);
  await pagina.fill("#correo", correo);
  await pagina.fill("#clave", clave);
  await pagina.click("button[type=submit]");
  await pagina.waitForLoadState("networkidle");
}
async function salir() {
  await contexto.clearCookies();
}

// 1. Registro y empresa nueva: el dueño queda en la pantalla de la segunda clave.
await pagina.goto(`${BASE}/registro`);
await pagina.fill("#nombre", "Dueña Dos Claves");
await pagina.fill("#correo", correo);
await pagina.fill("#clave", clave);
await pagina.check("input[name=terminos]");
await pagina.click("button[type=submit]");
await pagina.waitForURL("**/verificar-correo");
await pagina.click("text=Confirmar mi correo");
// El enlace deja la sesión abierta y sigue a «Tu negocio», en una sola pantalla.
await pagina.waitForURL("**/crear-empresa");
await pagina.fill("#empresa", `Ferretería Dos Claves ${sello}`);
await pagina.click("label.negocio-rubro:has-text('Ferretería')");
await pagina.click("button:has-text('Crear mi empresa')");
await pagina.waitForURL((u) => !u.pathname.endsWith("/crear-empresa"));
await pagina.goto(`${BASE}/inicio`);
await pagina.waitForURL("**/segunda-clave?motivo=duenos");
exigir((await texto()).includes("Los Administradores de una empresa necesitan una segunda clave"), "El dueño entró sin segunda clave");
await foto("01-obligatoria");
paso("el dueño sin segunda clave no pasa de la pantalla de activación");

// 2. Activación: contraseña, clave para la app, códigos de respaldo y primer código.
await pagina.fill("#clave", clave);
await pagina.click("button[type=submit]");
await pagina.waitForSelector("#secreto-totp");
const secreto = (await pagina.textContent("#secreto-totp")) ?? "";
const respaldo = await pagina.locator("#codigos-respaldo code").allTextContents();
exigir(secreto.replace(/\s/g, "").length >= 16 && respaldo.length === 10, "Sin clave o sin los 10 códigos de respaldo");
await foto("02-clave-y-respaldos");
await pagina.fill("#codigo", "000000");
await pagina.click("button[type=submit]");
await pagina.waitForFunction(() => document.body.innerText.includes("El código no es correcto"), null, { timeout: 15000 }).catch(() => null);
exigir((await texto()).includes("El código no es correcto"), `Un código malo no mostró el error: ${(await texto()).slice(0, 400)}`);
await pagina.fill("#codigo", totp(secreto));
await pagina.click("button[type=submit]");
await pagina.waitForURL("**/inicio**");
await foto("03-activa");
paso("activación con contraseña y código de la app; un código malo no activa");

// 3. Al volver a entrar pide el código: uno malo no entra, el de la app sí.
await salir();
await entrar();
await pagina.waitForURL("**/entrar/segunda-clave");
await pagina.goto(`${BASE}/inicio`);
await pagina.waitForURL("**/entrar**");
exigir(!pagina.url().endsWith("/inicio"), "Con la contraseña sola se llegó a Inicio");
await entrar();
await pagina.waitForURL("**/entrar/segunda-clave");
await pagina.fill("#codigo", "123456");
await pagina.click("button[type=submit]");
await pagina.waitForURL("**/entrar/segunda-clave?error=codigo");
await foto("04-codigo-malo");
await pagina.fill("#codigo", totp(secreto));
await pagina.click("button[type=submit]");
await pagina.waitForURL((u) => ["/inicio", "/arranque"].includes(u.pathname));
paso("el ingreso pide el código; con contraseña sola no se entra");

// 3b. Con una invitación que no sirve recordada en el navegador, el código igual lleva a su empresa y la invitación se olvida.
await salir();
await contexto.addCookies([{ name: "abasto_invitacion", value: "token-viejo-que-no-sirve", url: BASE, httpOnly: true, sameSite: "Lax" }]);
await entrar();
await pagina.waitForURL("**/entrar/segunda-clave");
await pagina.fill("#codigo", totp(secreto));
await pagina.click("button[type=submit]");
await pagina.waitForURL((u) => ["/inicio", "/arranque"].includes(u.pathname));
exigir(!(await contexto.cookies(BASE)).some((c) => c.name === "abasto_invitacion"), "La invitación que no sirve no se olvidó");
paso("una invitación que no sirve no desvía tampoco con la segunda clave");

// 4. Código de respaldo: entra una vez y no sirve dos veces.
for (const intento of [1, 2]) {
  await salir();
  await entrar();
  await pagina.waitForURL("**/entrar/segunda-clave");
  await pagina.fill("#codigo", respaldo[0]);
  await pagina.click("button[type=submit]");
  await pagina.waitForURL((u) => !u.pathname.startsWith("/entrar") || u.searchParams.has("error"));
  const dentro = !pagina.url().includes("/entrar");
  exigir(intento === 1 ? dentro : !dentro, `${intento === 1 ? "El código de respaldo no sirvió" : "El código de respaldo sirvió dos veces"} (${pagina.url()}, ${respaldo[0]})`);
}
await foto("05-respaldo-usado");
paso("un código de respaldo sirve una sola vez");

exigir(errores.length === 0, `Errores de la página: ${errores.join(" | ")}`);
await navegador.close();
console.log("Recorrido de la segunda clave: todo bien.");
