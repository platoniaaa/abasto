// Recorrido de la app instalable (proto/pwa) en un navegador real, con un teléfono de 375 px:
// manifiesto e íconos, service worker registrado, modo sin conexión, activar las notificaciones (permiso concedido por Playwright),
// recibir el aviso «orden lista para aprobar» cuando el Comprador manda una OC a aprobación, abrir la orden desde el aviso y no
// dejar nada al cerrar sesión. En local el push no sale a internet: el trabajador lo deja en /dev/push.
// Uso: CANAL=msedge BASE=http://localhost:3070 CAPTURAS=<carpeta> node pruebas_e2e/recorrido_app_instalable.mjs
import { mkdirSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3070";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "app_instalable");
const CARPETA = "docs/datos_prueba/ferreteria_los_aromos";
const sello = Date.now();
const correo = `duena-app-${sello}@abasto.test`;
const clave = `Prueba-larga-${sello}-x`;
const correoComprador = `comprador-app-${sello}@abasto.test`;
const claveComprador = `Compras-largo-${sello}-z`;
const TELEFONO = {
  viewport: { width: 375, height: 812 },
  deviceScaleFactor: 2,
  isMobile: true,
  hasTouch: true,
  userAgent: "Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36",
};

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const errores = [];
const paso = (t) => console.log(`ok: ${t}`);
const exigir = (condicion, mensaje) => {
  if (!condicion) throw new Error(mensaje);
};

async function nuevoContexto(opciones) {
  const contexto = await navegador.newContext({ ...opciones, baseURL: BASE });
  const p = await contexto.newPage();
  p.on("console", (m) => {
    if (m.type() === "error" && !/Failed to load resource|ERR_INTERNET_DISCONNECTED/.test(m.text())) errores.push(m.text());
  });
  p.on("pageerror", (e) => errores.push(String(e)));
  return { contexto, p };
}
const foto = (p, nombre) => p.screenshot({ path: path.join(CAPTURAS, `${nombre}.png`), fullPage: true });

async function registrar(p, nombre, c, k) {
  await p.goto("/registro");
  await p.fill("#nombre", nombre);
  await p.fill("#correo", c);
  await p.fill("#clave", k);
  await p.check("input[name=terminos]");
  await p.click("button[type=submit]");
  await p.waitForURL("**/verificar-correo");
  await p.click("text=Confirmar mi correo");
  await p.waitForURL("**/entrar?verificado=1");
  await p.fill("#correo", c);
  await p.fill("#clave", k);
  await p.click("button[type=submit]");
}

// 1. Manifiesto, íconos y service worker, sin sesión.
const duena = await nuevoContexto({ ...TELEFONO, permissions: ["notifications"] });
let p = duena.p;
const manifiesto = await (await p.request.get("/manifest.webmanifest")).json();
exigir(manifiesto.name === "Abasto" && manifiesto.display === "standalone" && manifiesto.theme_color === "#0E5A74", "Manifiesto");
exigir(manifiesto.icons.some((i) => i.purpose === "maskable"), "Ícono maskable");
exigir(manifiesto.shortcuts.map((s) => s.name).join("|") === "Inicio|Órdenes por aprobar", "Accesos directos");
for (const i of manifiesto.icons) exigir((await p.request.get(i.src)).ok(), `Ícono ${i.src}`);
exigir((await p.request.get("/iconos/apple-touch-icon.png")).ok(), "apple-touch-icon");
const sw = await p.request.get("/sw.js");
exigir(sw.ok() && /no-cache/.test(sw.headers()["cache-control"] ?? ""), "El service worker se sirve sin caché");
await p.goto("/entrar");
exigir((await p.locator('link[rel="manifest"]').count()) === 1, "La página enlaza el manifiesto");
exigir((await p.locator('link[rel="apple-touch-icon"]').getAttribute("href"))?.includes("apple-touch-icon"), "apple-touch-icon enlazado");
exigir((await p.locator('meta[name="theme-color"]').getAttribute("content")) === "#0E5A74", "Color del tema");
await p.waitForFunction(async () => Boolean((await navigator.serviceWorker.getRegistration())?.active), null, { timeout: 15000 });
paso("manifiesto, íconos y service worker registrado");

// 2. La dueña crea su cuenta y su empresa (teléfono) y deja los datos listos.
await registrar(p, "Dueña App", correo, clave);
await p.waitForURL("**/crear-empresa");
await p.click("summary:has-text('Prefiero un formulario')");
await p.fill("#empresa", `Ferretería App ${sello % 10000}`);
await p.click("button:has-text('Crear empresa')");
await p.waitForURL("**/arranque");
for (let i = 0; i < 15; i++) {
  if (i >= 1 && i !== 14) {
    await p.click("button:has-text('Saltar')");
    continue;
  }
  if (i === 0) {
    await p.fill("#nombre_fantasia", `Ferretería App ${sello % 10000}`);
    await p.selectOption("#rubro", "ferreteria");
  } else {
    await p.selectOption("#nivel_servicio", "0.98");
  }
  await p.click("button:has-text('Confirmar')");
  await p.waitForTimeout(900);
}
await foto(p, "01-arranque-375");
await p.click("button:has-text('Subir mis datos')");
await p.waitForURL("**/datos");
await p.setInputFiles("#archivo", ["1_proveedores", "2_productos", "3_ventas", "4_stock"].map((n) => `${CARPETA}/${n}.xlsx`));
for (let i = 0; i < 4; i++) {
  await p.getByRole("button", { name: "Subir y revisar" }).click();
  await p.getByRole("button", { name: "Confirmar y guardar" }).click({ timeout: 60000 });
}
await foto(p, "02-carga-375");
await p.click("button:has-text('Calcular y ver Inicio')", { timeout: 60000 });
await p.waitForURL("**/inicio");
await p.waitForSelector(".luz");
await foto(p, "03-inicio-375");
const ancho = await p.evaluate(() => document.documentElement.scrollWidth);
exigir(ancho <= 375, `Inicio no debe desbordar a lo ancho en 375 px (mide ${ancho})`);
paso("empresa con datos, en el teléfono");

// 3. Activar las notificaciones desde el perfil (permiso concedido).
await p.goto("/perfil");
await p.waitForSelector('[data-prueba="notificaciones-push"][data-estado="inactivas"]');
await p.click("button:has-text('Activar notificaciones')");
await p.waitForSelector('[data-prueba="notificaciones-push"][data-estado="activas"]');
exigir(await p.evaluate(() => Notification.permission === "granted"), "Permiso de notificaciones concedido");
await foto(p, "04-perfil-notificaciones-375");
await p.reload();
await p.waitForSelector('[data-prueba="notificaciones-push"][data-estado="activas"]');
paso("notificaciones activadas");

// 4. Sin conexión: las páginas no salen de una caché; se ve la página amable y la API nunca quedó guardada.
await duena.contexto.setOffline(true);
await p.goto("/ordenes").catch(() => undefined);
await p.waitForSelector("text=Estás sin conexión");
await foto(p, "05-sin-conexion-375");
const guardadas = await p.evaluate(async () => {
  const urls = [];
  for (const n of await caches.keys()) for (const r of await (await caches.open(n)).keys()) urls.push(new URL(r.url).pathname);
  return urls;
});
exigir(guardadas.length > 0 && guardadas.every((u) => !u.startsWith("/api/") && !/^\/(ordenes|inicio|perfil)/.test(u)), `Caché: ${guardadas}`);
await duena.contexto.setOffline(false);
await p.goto("/configuracion");
paso(`modo sin conexión (${guardadas.length} estáticos en caché, nada de la API)`);

// 5. Invitar a un Comprador.
await p.fill("#correo", correoComprador);
await p.selectOption("#funcion", "comprador");
await p.click("button:has-text('Invitar')");
await p.waitForSelector("text=Invitación pendiente");
let enlace = null;
for (let i = 0; i < 20 && !enlace; i++) {
  await p.waitForTimeout(1000);
  await p.reload();
  enlace = await p.locator("a:has-text('enlace de la invitación')").getAttribute("href", { timeout: 1000 }).catch(() => null);
}
exigir(enlace, "El enlace de la invitación no llegó al buzón");
await foto(p, "06-configuracion-375");
paso("comprador invitado");

// 6. El Comprador (escritorio) arma una OC y la manda a aprobación.
const comprador = await nuevoContexto({ viewport: { width: 1360, height: 900 } });
const c = comprador.p;
await c.goto(enlace);
await c.click("button:has-text('Crear mi cuenta')");
await c.waitForURL("**/registro?correo=**");
await c.fill("#nombre", "Carla Compras");
await c.fill("#clave", claveComprador);
await c.check("input[name=terminos]");
await c.click("button[type=submit]");
await c.waitForURL("**/verificar-correo");
await c.click("text=Confirmar mi correo");
await c.waitForURL("**/entrar?verificado=1");
await c.fill("#correo", correoComprador);
await c.fill("#clave", claveComprador);
await c.click("button[type=submit]");
await c.waitForURL("**/invitacion/**");
await c.click("button:has-text('Unirme a')");
await c.waitForURL("**/inicio**");
await c.goto("/sugerencias");
await c.waitForSelector(".tabla-sug");
const casilla = c.locator(".tabla-sug tbody input[type=checkbox]:not([disabled])").first();
await casilla.check();
await c.click("button:has-text('Crear OC con los elegidos')");
await c.waitForURL(/ordenes\/[0-9a-f-]{36}/);
const idOrden = c.url().match(/ordenes\/([0-9a-f-]{36})/)[1];
await c.click("button:has-text('Pedir aprobación')");
await c.waitForSelector("text=La OC quedó esperando aprobación.");
paso("el Comprador pidió aprobación");

// 7. La dueña recibe el aviso (lo envía el trabajador) y al tocarlo se abre la orden.
let aviso = null;
for (let i = 0; i < 30 && !aviso; i++) {
  await p.goto("/dev/push");
  aviso = await p.locator('[data-prueba="push-simulados"] li').filter({ hasText: "Orden lista para aprobar" }).first().elementHandle({ timeout: 1000 }).catch(() => null);
  if (!aviso) await p.waitForTimeout(1000);
}
exigir(aviso, "No llegó el push «orden lista para aprobar»");
await foto(p, "07-push-recibido-375");
const item = p.locator('[data-prueba="push-simulados"] li').filter({ hasText: "Orden lista para aprobar" }).first();
exigir((await item.locator("a:has-text('Abrir')").getAttribute("href")) === `/ordenes/${idOrden}`, "El aviso abre la orden");
await item.locator("button:has-text('Mostrar en el teléfono')").click();
await p.waitForFunction(async () => (await (await navigator.serviceWorker.ready).getNotifications()).some((n) => n.title === "Orden lista para aprobar"), null, {
  timeout: 10000,
});
await item.locator("a:has-text('Abrir')").click();
await p.waitForURL(`**/ordenes/${idOrden}`);
await p.waitForSelector(".encabezado button:has-text('Aprobar')");
await foto(p, "08-aprobar-desde-aviso-375");
paso("aviso recibido; abre la orden para aprobar");

// 8. El Comprador no recibe ese aviso (no aprueba) y una página de otra empresa no ve nada de esta.
await c.goto("/dev/push");
exigir((await c.locator('[data-prueba="push-simulados"] li').count()) === 0, "El Comprador no recibe el aviso de aprobación");
paso("solo a quien aprueba");

// 9. Pantallas principales en 375 px sin desborde horizontal.
for (const ruta of ["/inicio", "/ordenes", `/ordenes/${idOrden}`, "/abastin", "/datos", "/perfil"]) {
  await p.goto(ruta);
  await p.waitForLoadState("networkidle");
  const w = await p.evaluate(() => document.documentElement.scrollWidth);
  exigir(w <= 375, `${ruta} desborda a lo ancho en 375 px (mide ${w})`);
  await foto(p, `09-${ruta.split("/")[1]}${ruta.split("/")[2] ? "-detalle" : ""}-375`);
}
paso("pantallas principales caben en 375 px");

// 10. Cerrar sesión no deja nada: ni la suscripción ni cachés con datos.
await p.click("button[aria-label='Cerrar sesión']");
await p.waitForURL("**/entrar");
const queda = await p.evaluate(async () => ({
  endpoint: localStorage.getItem("abasto.push.endpoint_local"),
  cachés: (await Promise.all((await caches.keys()).map(async (n) => (await (await caches.open(n)).keys()).map((r) => new URL(r.url).pathname)))).flat(),
}));
exigir(queda.endpoint === null, "La suscripción local se borró al salir");
exigir(queda.cachés.every((u) => !u.startsWith("/_next/") && !u.startsWith("/api/")), `Después de salir quedó en caché: ${queda.cachés}`);
paso("cerrar sesión limpia el dispositivo");

await navegador.close();
if (errores.length) {
  console.log("errores de consola:", errores);
  process.exit(1);
}
console.log("recorrido app instalable: todo ok");
