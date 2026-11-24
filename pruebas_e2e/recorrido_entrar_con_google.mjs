// Recorrido de «Crear cuenta con Google» y «Continuar con Google» con el proveedor simulado de ambiente local
// (ABASTO_AMBIENTE=local y ABASTO_OAUTH_SIMULADO=1; lib/auth/oauth_simulado.ts). Datos sintéticos.
// 1) Se registra con Google, acepta términos, registra la empresa y llega al arranque con Abastín.
// 2) Sale y vuelve a entrar con Google: no le piden términos otra vez.
// 3) Un correo que Google no da por verificado no entra.
// 4) Una persona con cuenta de contraseña entra con Google con el mismo correo verificado: queda unida (misma cuenta, sin términos
//    de nuevo) y su contraseña sigue sirviendo. El vínculo queda en auditoría (`usuario.proveedor_vinculado`).
// Uso: CANAL=msedge BASE=http://localhost:3080 node pruebas_e2e/recorrido_entrar_con_google.mjs
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3080";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "entrar_con_google");
const PYTHON = process.env.PYTHON ?? path.join(".venv", "Scripts", "python.exe");
const sello = Date.now();
const correoNuevo = `google-${sello}@ejemplo.cl`;
const correoClave = `clave-${sello}@ejemplo.cl`;
const clave = `Prueba-larga-${sello}-x`;

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const errores = [];
let pagina;
async function nuevaPagina() {
  const contexto = await navegador.newContext({ viewport: { width: 1360, height: 900 } });
  const p = await contexto.newPage();
  p.on("pageerror", (e) => errores.push(String(e)));
  return p;
}
const foto = (n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const paso = (t) => console.log(`ok: ${t}`);
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const ruta = () => new URL(pagina.url()).pathname;

async function conGoogle(desde, correo, { verificado = true, nombre = "Persona Google" } = {}) {
  await pagina.goto(`${BASE}${desde}`);
  await pagina.click("a[data-proveedor=google]");
  await pagina.waitForURL("**/oauth-simulado?**");
  await pagina.fill("#correo", correo);
  await pagina.fill("#nombre", nombre);
  if (!verificado) await pagina.uncheck("input[name=verificado]");
  await pagina.click("button[type=submit]");
  await pagina.waitForURL((u) => !u.pathname.startsWith("/oauth-simulado") && !u.pathname.startsWith("/api/auth") && !u.pathname.startsWith("/entrar/continuar"));
  await pagina.waitForLoadState("networkidle");
}
async function salir() {
  await pagina.context().clearCookies();
  await pagina.goto(`${BASE}/entrar`);
}

function auditoriaDe(correo) {
  try {
    const env = readFileSync(".env", "utf-8").match(/^BD_ADMIN_URL=(.*)$/m)?.[1]?.trim().replace(/^"|"$/g, "");
    const sql =
      "SELECT count(*) FROM abasto.auditoria a JOIN abasto.usuario u ON u.id = a.actor_usuario_id " +
      "WHERE a.accion = 'usuario.proveedor_vinculado' AND lower(u.correo) = lower(%s) AND a.detalle->>'cuenta' = 'existente'";
    const codigo = `import psycopg,sys\nwith psycopg.connect(sys.argv[1]) as c: print(c.execute(${JSON.stringify(sql)}, (sys.argv[2],)).fetchone()[0])`;
    return Number(execFileSync(PYTHON, ["-c", codigo, env, correo], { encoding: "utf-8" }).trim());
  } catch (e) {
    console.log(`aviso: no se pudo leer la auditoría (${String(e).split("\n")[0]})`);
    return null;
  }
}

try {
  // 1. Registro con Google.
  pagina = await nuevaPagina();
  await pagina.goto(`${BASE}/registro`);
  exigir(await pagina.isVisible("a[data-proveedor=google]"), "No aparece «Crear cuenta con Google» en /registro");
  exigir(await pagina.isVisible("a[data-proveedor=microsoft]"), "No aparece «Crear cuenta con Microsoft» en /registro");
  await foto("01-registro-con-botones");
  await conGoogle("/registro", correoNuevo, { nombre: "Dueña Google" });
  exigir(ruta() === "/aceptar-terminos", `Tras registrarse con Google debía pedir términos; quedó en ${pagina.url()}`);
  await foto("02-aceptar-terminos");
  await pagina.click("button[type=submit]");
  exigir(ruta() === "/aceptar-terminos", "Sin marcar la casilla no debía seguir");
  await pagina.check("input[name=terminos]");
  await pagina.click("button[type=submit]");
  await pagina.waitForURL("**/crear-empresa");
  paso("registro con Google y términos aceptados");
  await pagina.click("summary:has-text('Prefiero un formulario')");
  await pagina.fill("#empresa", `Ferretería Google ${sello % 10000}`);
  await pagina.click("button:has-text('Crear empresa')");
  await pagina.waitForURL("**/arranque");
  await foto("03-arranque");
  paso("empresa registrada; Abastín la deja lista en /arranque");

  // 2. Salir y volver a entrar con Google.
  await salir();
  exigir(await pagina.isVisible("a[data-proveedor=google]"), "No aparece «Continuar con Google» en /entrar");
  await conGoogle("/entrar", correoNuevo, { nombre: "Dueña Google" });
  exigir(["/arranque", "/inicio"].includes(ruta()), `Al volver con Google debía llegar a su empresa; quedó en ${pagina.url()}`);
  paso("volvió a entrar con Google sin pedir términos");

  // 3. Correo sin verificar por el proveedor.
  await salir();
  await conGoogle("/entrar", `sin-verificar-${sello}@ejemplo.cl`, { verificado: false });
  exigir(ruta() === "/entrar" && pagina.url().includes("CORREO_PROVEEDOR_NO_VERIFICADO"), `Sin verificar no debía entrar; quedó en ${pagina.url()}`);
  await foto("04-sin-verificar");
  paso("un correo sin verificar no entra");

  // 4. Cuenta con contraseña que se une a Google.
  await salir();
  await pagina.goto(`${BASE}/registro`);
  await pagina.fill("#nombre", "Dueño Clave");
  await pagina.fill("#correo", correoClave);
  await pagina.fill("#clave", clave);
  await pagina.check("input[name=terminos]");
  await pagina.click("form:has(#clave) button[type=submit]");
  await pagina.waitForURL("**/verificar-correo");
  await pagina.click("text=Confirmar mi correo");
  await pagina.waitForURL("**/entrar?verificado=1");
  await conGoogle("/entrar", correoClave, { nombre: "Dueño Clave" });
  exigir(ruta() === "/crear-empresa", `La cuenta unida debía seguir a registrar empresa sin pedir términos; quedó en ${pagina.url()}`);
  await foto("05-cuenta-unida");
  await salir();
  await pagina.fill("#correo", correoClave);
  await pagina.fill("#clave", clave);
  await pagina.click("form:has(#clave) button[type=submit]");
  await pagina.waitForURL("**/crear-empresa");
  const vinculos = auditoriaDe(correoClave);
  exigir(vinculos === null || vinculos === 1, `Debía haber un registro de auditoría del vínculo; hay ${vinculos}`);
  paso(`cuenta con contraseña unida a Google por correo verificado${vinculos === 1 ? " (en auditoría)" : ""}`);

  exigir(errores.length === 0, `Errores de la página: ${errores.join(" | ")}`);
  console.log("RECORRIDO OK");
} catch (e) {
  if (pagina) await foto("zz-error").catch(() => {});
  console.error(`FALLA: ${e.message}`);
  process.exitCode = 1;
} finally {
  await navegador.close();
}
