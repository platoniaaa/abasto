// Graba el video «Mira cómo trabaja» de la portada sobre la app real en local, con una empresa y datos inventados.
// Con la base, la API, el trabajador y la web ya levantados (infra/local/levantar_3090.ps1 -Construir -SegundaClave no), desde la raíz:
//   BASE=http://localhost:3090 PLAYWRIGHT_BROWSERS_PATH=~/.cache/ms-playwright node pruebas_e2e/grabar_recorrido.mjs
// Variables: BASE, CANAL (msedge o chrome), SALIDA (carpeta del video), CAPTURAS (fotogramas para revisar), FFMPEG.
// Solo ambiente local: el registro exige el enlace de verificación en pantalla y el correo de la orden tiene que quedar en el buzón
// de archivos (.buzon/ o ABASTO_BUZON_DIR exportada); si no, el recorrido se detiene. No lee .env.
// La preparación (cuenta, empresa, planillas y cálculo) queda fuera del video. Solo durante la grabación se inyecta en la página:
// los textos superpuestos, el cursor, y un estilo que oculta la franja y el pie del ambiente local, la insignia del plan y el
// formulario «Meses fuertes» de la ficha del producto (para que «¿Por qué esta cantidad?» quede a la vista).
// Los fotogramas salen del screencast de Chromium y se codifican en VP9 con el ffmpeg que ya trae Playwright (sin MP4: no tiene H.264).
// La portada usa además `recorrido.mp4` (iPhone) y `recorrido-poster.webp`: después de grabar se convierten aparte, con un ffmpeg completo.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3090";
const SALIDA = process.env.SALIDA ?? path.join("apps", "web", "public", "portada");
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "recorrido");
const BUZON = process.env.ABASTO_BUZON_DIR ?? ".buzon";
const ANCHO = 1280;
const ALTO = 800;
const FPS = 25;
const EMPRESA = "Comercial Horizonte";
const NOTA_PREMIUM = "Envío y conexión con tu sistema incluidos en Premium";

const exigir = (condicion, mensaje) => {
  if (!condicion) throw new Error(mensaje);
};
const paso = (t) => console.log(`ok: ${t}`);
exigir(/^http:\/\/(localhost|127\.0\.0\.1):\d+$/.test(BASE), "Solo se graba contra la web local");

function buscarFfmpeg() {
  if (process.env.FFMPEG) return process.env.FFMPEG;
  const raices = [
    process.env.PLAYWRIGHT_BROWSERS_PATH,
    path.join(homedir(), ".cache", "ms-playwright"),
    process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, "ms-playwright"),
  ].filter((r) => r && existsSync(r));
  for (const raiz of raices) {
    for (const carpeta of readdirSync(raiz).filter((n) => n.startsWith("ffmpeg-"))) {
      const programa = readdirSync(path.join(raiz, carpeta)).find((n) => /^ffmpeg-(win64\.exe|linux|mac)/.test(n));
      if (programa) return path.join(raiz, carpeta, programa);
    }
  }
  throw new Error("No encontré el ffmpeg de Playwright; indica FFMPEG");
}

// ------------------------------------------------------------------------------------------------------------ datos inventados
const PROVEEDORES = [
  ["AND", "Distribuidora Andina Demo", 5, "pedidos.andina@abasto.test"],
  ["VAL", "Pinturas del Valle Demo", 6, "pedidos.valle@abasto.test"],
  ["SUR", "Eléctrica Sur Demo", 4, "pedidos.sur@abasto.test"],
];
// código, descripción, costo, proveedor, venta diaria, días de stock
const PRODUCTOS = [
  ["P-101", 'Tornillo volcanita 6x1 (caja 100)', 1890, "AND", 7, 1],
  ["P-102", 'Clavo corriente 2" (kg)', 1450, "AND", 5, 2],
  ["P-103", 'Disco de corte metal 4 1/2"', 690, "AND", 9, 11],
  ["P-104", "Guante de trabajo reforzado", 1990, "AND", 4, 3],
  ["P-105", "Candado de bronce 40 mm", 3490, "AND", 1.2, 140],
  ["P-106", 'Bisagra acero 3" (par)', 990, "AND", 4, 10],
  ["P-107", "Huincha de medir 5 m", 2790, "AND", 2.5, 4],
  ["P-108", "Silicona neutra 280 ml", 2350, "AND", 6, 11],
  ["P-201", "Látex interior blanco 1 gl", 8900, "VAL", 4, 2],
  ["P-202", "Esmalte al agua blanco 1/4 gl", 5200, "VAL", 4, 12],
  ["P-203", "Rodillo antigota 22 cm", 2650, "VAL", 3, 5],
  ["P-204", 'Brocha 3"', 1290, "VAL", 3.5, 160],
  ["P-205", "Diluyente sintético 1 L", 1750, "VAL", 4, 12],
  ["P-206", "Pasta muro 6 kg", 4980, "VAL", 2.2, 95],
  ["P-301", "Cable libre halógeno 2,5 mm (rollo)", 28900, "SUR", 0.8, 3],
  ["P-302", "Enchufe doble 10 A", 1690, "SUR", 5, 10],
  ["P-303", "Ampolleta LED 9 W", 790, "SUR", 12, 2],
  ["P-304", "Interruptor simple", 1190, "SUR", 6, 11],
  ["P-305", "Cinta aisladora 20 m", 450, "SUR", 6, 120],
  ["P-306", "Automático 16 A", 3990, "SUR", 1, 75],
];

/** Las cuatro planillas en CSV, con 180 días de ventas que terminan ayer y semilla fija. */
function escribirPlanillas(carpeta) {
  let semilla = 20261201;
  const azar = () => (semilla = (semilla * 16807) % 2147483647) / 2147483647;
  const dia = (atras) => {
    const d = new Date();
    d.setDate(d.getDate() - atras);
    return d.toLocaleDateString("sv-SE").split("-").reverse().join("-");
  };
  const csv = (filas) => "﻿" + filas.map((f) => f.map((v) => `"${String(v).replaceAll('"', '""')}"`).join(";")).join("\r\n") + "\r\n";
  const ventas = [["Código producto", "Sucursal", "Fecha", "Cantidad"]];
  const stock = [["Código producto", "Sucursal", "Stock", "Fecha"]];
  for (const [codigo, , , , media, cobertura] of PRODUCTOS) {
    for (let atras = 1; atras <= 180; atras++) {
      const cantidad = Math.max(0, Math.round(media * (0.55 + azar() * 0.9)));
      if (cantidad) ventas.push([codigo, "Sucursal principal", dia(atras), cantidad]);
    }
    stock.push([codigo, "Sucursal principal", Math.round(media * cobertura), dia(1)]);
  }
  const archivos = {
    "1_proveedores.csv": [["Código proveedor", "Nombre", "Plazo (días)", "Correo de pedidos"], ...PROVEEDORES],
    "2_productos.csv": [
      ["Código producto", "Descripción", "Costo unitario", "Unidad", "Proveedor"],
      ...PRODUCTOS.map(([codigo, descripcion, costo, proveedor]) => [codigo, descripcion, costo, "unidad", proveedor]),
    ],
    "3_ventas.csv": ventas,
    "4_stock.csv": stock,
  };
  mkdirSync(carpeta, { recursive: true });
  return Object.entries(archivos).map(([nombre, filas]) => {
    const ruta = path.join(carpeta, nombre);
    writeFileSync(ruta, csv(filas), "utf-8");
    return ruta;
  });
}

const correosDe = (tipo) =>
  existsSync(BUZON)
    ? readdirSync(BUZON)
        .filter((f) => f.endsWith(".json"))
        .sort()
        .map((f) => JSON.parse(readFileSync(path.join(BUZON, f), "utf-8")))
        .filter((m) => !tipo || m.tipo === tipo)
    : [];

// ------------------------------------------------------------------------------------------------------------ preparación
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const opciones = { viewport: { width: ANCHO, height: ALTO }, locale: "es-CL", timezoneId: "America/Santiago" };

async function preparar() {
  const contexto = await navegador.newContext(opciones);
  const p = await contexto.newPage();
  const sello = Date.now() % 100000000;
  const antes = correosDe().length;
  await p.goto(`${BASE}/registro`);
  await p.fill("#nombre", "Equipo Compras");
  await p.fill("#correo", `compras.${sello}@abasto.test`);
  await p.fill("#clave", `Clave-inventada-${sello}-${Math.random().toString(36).slice(2)}`);
  await p.check("input[name=terminos]");
  await p.click("button[type=submit]:has-text('Crear cuenta')");
  await p.waitForURL("**/verificar-correo");
  await p.click("text=Confirmar mi correo"); // el enlace en pantalla existe solo en local
  await p.waitForURL("**/crear-empresa");
  exigir(correosDe().length > antes, "El correo no quedó en el buzón local: no se puede asegurar que no salga a internet");
  paso("ambiente local con buzón de archivos");
  await p.fill("#empresa", EMPRESA);
  await p.click("label.negocio-rubro:has-text('Ferretería')");
  await p.click("button:has-text('Crear mi empresa')");
  await p.waitForURL("**/arranque");
  await p.click("label.bienvenida__opcion:has-text('Quedarme sin stock')");
  await p.click("button:has-text('Ir a mi Inicio')");
  await p.waitForURL("**/inicio");
  await p.goto(`${BASE}/datos`);
  await p.setInputFiles("#archivo", escribirPlanillas(path.join(tmpdir(), `abasto-recorrido-${sello}`)));
  for (let i = 0; i < 4; i++) {
    await p.getByRole("button", { name: "Subir y revisar" }).click();
    await p.getByRole("button", { name: "Confirmar y guardar" }).click({ timeout: 60000 });
  }
  await p.click("button:has-text('Calcular y ver Inicio')", { timeout: 60000 });
  await p.waitForURL("**/inicio");
  await p.waitForSelector(".luz", { timeout: 60000 });
  const estado = await contexto.storageState();
  await contexto.close();
  paso("empresa inventada con datos y cálculo");
  return estado;
}

// ------------------------------------------------------------------------------------------------- capa que solo ve la grabación
function capa({ ancho }) {
  if (window.top !== window) return;
  const CLAVE = "grabacion";
  const leer = () => JSON.parse(sessionStorage.getItem(CLAVE) ?? "{}");
  const montar = () => {
    if (document.getElementById("g-capa")) return;
    const estilo = document.createElement("style");
    estilo.textContent = `
      .franja, body > footer, .identidad-empresa .chip, nav.lateral .chip, nextjs-portal { display: none !important; }
      .grid.g2 > .grid { align-content: start; }
      .grid.g2 > .grid > section:has(#factor-alta) { display: none !important; }
      html { scrollbar-width: none; scroll-behavior: auto !important; }
      #g-capa { position: fixed; inset: 0; z-index: 2147483647; pointer-events: none; font-family: var(--fuente-texto, system-ui), system-ui, sans-serif; }
      #g-velo { position: absolute; inset: 0; background: #f7f3ea; opacity: 0; transition: opacity .32s ease; }
      #g-pie { position: absolute; left: 0; right: 0; bottom: 22px; display: flex; flex-direction: column; align-items: center; gap: 10px;
        opacity: 0; transform: translateY(8px); transition: opacity .4s ease, transform .4s ease; }
      #g-pie.ver { opacity: 1; transform: none; }
      #g-texto { background: #0E5A74; color: #fff; font-size: 30px; line-height: 1.25; font-weight: 700; padding: 15px 30px; border-radius: 14px;
        box-shadow: 0 10px 30px rgba(7,40,52,.35); max-width: ${ancho - 120}px; text-align: center; }
      #g-nota, #g-vista { background: #fdf0cc; color: #0b3f52; border: 2px solid #0E5A74; font-size: 18px; font-weight: 600; padding: 7px 18px;
        border-radius: 999px; box-shadow: 0 6px 18px rgba(7,40,52,.22); }
      #g-vista { position: absolute; top: 108px; right: 28px; }
      #g-cierre { position: absolute; inset: 0; background: #0E5A74; display: flex; flex-direction: column; align-items: center; justify-content: center;
        gap: 34px; opacity: 0; transition: opacity .6s ease; color: #fff; }
      #g-cierre.ver { opacity: 1; }
      #g-cierre img { width: 440px; height: auto; }
      #g-cierre p { margin: 0; font-size: 38px; font-weight: 700; text-align: center; }
      #g-cierre small { font-size: 20px; font-weight: 600; background: #fdf0cc; color: #0b3f52; padding: 9px 22px; border-radius: 999px; }
      #g-cursor { position: absolute; left: 0; top: 0; width: 30px; height: 30px; filter: drop-shadow(0 2px 3px rgba(0,0,0,.4)); }
      .g-onda { position: absolute; width: 56px; height: 56px; margin: -28px 0 0 -28px; border-radius: 50%; border: 4px solid #0E5A74;
        background: rgba(242,176,53,.45); animation: g-onda .6s ease-out forwards; }
      @keyframes g-onda { from { transform: scale(.25); opacity: 1; } to { transform: scale(1.25); opacity: 0; } }
      #g-latido { position: absolute; right: 0; top: 0; width: 1px; height: 1px; background: #0E5A74; animation: g-latido .2s steps(2) infinite; }
      @keyframes g-latido { to { opacity: .02; } }`;
    const raiz = document.createElement("div");
    raiz.id = "g-capa";
    raiz.setAttribute("aria-hidden", "true");
    raiz.innerHTML = `<div id="g-velo"></div><div id="g-pie"><div id="g-nota" hidden></div><div id="g-texto"></div></div>
      <div id="g-vista" hidden></div>
      <div id="g-cierre" hidden><img src="/marca/abasto-logo-horizontal-crema.png" alt=""><p></p><small></small></div>
      <svg id="g-cursor" viewBox="0 0 24 24"><path d="M4 2l15 12.2-6.6.5 3.8 6.7-3.1 1.6-3.6-6.9L4 20.6z" fill="#fff" stroke="#102a33" stroke-width="1.5"/></svg>
      <div id="g-latido"></div>`;
    document.documentElement.append(estilo, raiz);
    const $ = (id) => document.getElementById(id);
    const mover = (x, y) => ($("g-cursor").style.transform = `translate(${x - 5}px, ${y - 2}px)`);
    const pintar = () => {
      const e = leer();
      $("g-texto").textContent = e.texto ?? "";
      $("g-pie").classList.toggle("ver", Boolean(e.texto));
      $("g-nota").hidden = !e.nota;
      $("g-nota").textContent = e.nota ?? "";
      $("g-vista").hidden = !e.vista;
      $("g-vista").textContent = e.vista ?? "";
      $("g-velo").style.opacity = e.velo ? "1" : "0";
      mover(e.x ?? 900, e.y ?? 520);
    };
    // En una página nueva se repone lo que se veía (el velo entra puesto, sin parpadeo).
    $("g-velo").style.transition = "none";
    pintar();
    requestAnimationFrame(() => requestAnimationFrame(() => ($("g-velo").style.transition = "")));
    window.__grabacion = (cambios) => {
      sessionStorage.setItem(CLAVE, JSON.stringify({ ...leer(), ...cambios }));
      pintar();
    };
    window.__cierre = (texto, nota) => {
      const c = $("g-cierre");
      c.querySelector("p").textContent = texto;
      c.querySelector("small").textContent = nota;
      c.hidden = false;
      $("g-cursor").style.display = "none";
      requestAnimationFrame(() => requestAnimationFrame(() => c.classList.add("ver")));
    };
    addEventListener("mousemove", (ev) => {
      mover(ev.clientX, ev.clientY);
      sessionStorage.setItem(CLAVE, JSON.stringify({ ...leer(), x: ev.clientX, y: ev.clientY }));
    }, true);
    addEventListener("mousedown", (ev) => {
      const onda = document.createElement("div");
      onda.className = "g-onda";
      onda.style.left = `${ev.clientX}px`;
      onda.style.top = `${ev.clientY}px`;
      raiz.append(onda);
      setTimeout(() => onda.remove(), 700);
    }, true);
  };
  if (document.readyState === "loading") addEventListener("DOMContentLoaded", montar);
  else montar();
  // La hidratación de React puede quitar nodos ajenos: se reponen.
  setInterval(() => document.body && montar(), 100);
}

// ------------------------------------------------------------------------------------------------------------ grabación
async function grabar(estado) {
  const contexto = await navegador.newContext({ ...opciones, storageState: estado, bypassCSP: true });
  await contexto.addInitScript(capa, { ancho: ANCHO });
  const p = await contexto.newPage();
  const errores = [];
  p.on("pageerror", (e) => errores.push(String(e)));
  await p.goto(`${BASE}/inicio`);
  await p.waitForSelector(".luz");
  await p.waitForFunction(() => Boolean(window.__grabacion));
  await p.evaluate(() => document.fonts.ready);

  const cdp = await contexto.newCDPSession(p);
  const cuadros = [];
  let acumulado = 0;
  let desde = null;
  const reloj = () => acumulado + (desde === null ? 0 : (Date.now() - desde) / 1000);
  let ultimo = null;
  cdp.on("Page.screencastFrame", ({ data, sessionId }) => {
    cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
    ultimo = Buffer.from(data, "base64");
    if (desde !== null) cuadros.push({ t: reloj(), imagen: ultimo });
  });
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: ANCHO, maxHeight: ALTO, everyNthFrame: 1 });

  const dormir = (s) => p.waitForTimeout(Math.max(0, s * 1000));
  const hasta = (t) => dormir(t - reloj());
  const pausar = () => {
    acumulado = reloj();
    desde = null;
  };
  const seguir = async () => {
    await dormir(0.3);
    desde = Date.now();
    if (ultimo) cuadros.push({ t: reloj(), imagen: ultimo });
  };
  const poner = (cambios) => p.evaluate((c) => window.__grabacion(c), cambios);
  let raton = { x: 900, y: 520 };
  async function apuntar(objetivo, segundos = 0.7) {
    await objetivo.waitFor();
    const caja = await objetivo.boundingBox();
    exigir(caja && caja.y >= 0 && caja.y + caja.height <= ALTO, `El objetivo no está a la vista: ${objetivo}`);
    const fin = { x: caja.x + Math.min(caja.width / 2, 160), y: caja.y + caja.height / 2 };
    const inicio = raton;
    const t0 = Date.now();
    for (let k = 0; k < 1; ) {
      k = Math.min(1, (Date.now() - t0) / (segundos * 1000));
      const s = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
      await p.mouse.move(inicio.x + (fin.x - inicio.x) * s, inicio.y + (fin.y - inicio.y) * s);
      await dormir(0.016);
    }
    raton = fin;
  }
  async function clic(objetivo) {
    await apuntar(objetivo);
    await dormir(0.15);
    await p.mouse.down();
    await p.mouse.up();
    await dormir(0.25);
  }
  /** Clic que cambia de página: velo suave antes de soltar el botón, la frase nueva bajo el velo y la página ya lista al descubrir. */
  async function ir(objetivo, listo, texto) {
    await apuntar(objetivo);
    await dormir(0.15);
    await p.mouse.down();
    await dormir(0.2);
    await poner({ velo: true });
    await dormir(0.33);
    await p.mouse.up();
    await listo();
    await p.waitForFunction(() => Boolean(window.__grabacion));
    await p.evaluate(() => window.scrollTo(0, 0));
    await poner(texto ? { texto } : {});
    await dormir(0.2);
    await poner({ velo: false });
  }
  const desplazar = (y, segundos = 1.2) =>
    p.evaluate(
      ([destino, ms]) =>
        new Promise((listo) => {
          const origen = window.scrollY;
          const meta = Math.max(0, Math.min(destino, document.documentElement.scrollHeight - innerHeight));
          const t0 = performance.now();
          const avanzar = (t) => {
            const k = Math.min(1, (t - t0) / ms);
            const s = k < 0.5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2;
            window.scrollTo(0, origen + (meta - origen) * s);
            if (k < 1) requestAnimationFrame(avanzar);
            else listo();
          };
          requestAnimationFrame(avanzar);
        }),
      [y, segundos * 1000],
    );
  /** Posición de desplazamiento que deja el elemento a `margen` px del borde superior. */
  const alturaDe = (objetivo, margen) => objetivo.evaluate((el, m) => el.getBoundingClientRect().top + window.scrollY - m, margen);
  mkdirSync(CAPTURAS, { recursive: true });
  const marcas = [];
  const foto = async (nombre) => {
    marcas.push([nombre, reloj()]);
    await p.screenshot({ path: path.join(CAPTURAS, `${nombre}.png`) });
  };
  const menu = (texto) => p.locator("nav.lateral .menu a", { hasText: texto }).first();

  // Escena 1 (0–9 s): Inicio con el riesgo y el sobrestock.
  await poner({ texto: "Cada mañana sabes qué está en riesgo", nota: "", vista: "", velo: false });
  await p.mouse.move(raton.x, raton.y);
  await dormir(0.7);
  const poster = await p.screenshot({ type: "jpeg", quality: 82 });
  await seguir();
  await foto("01-inicio");
  await hasta(2.2);
  const semaforo = p.getByRole("heading", { name: "Cómo está tu stock hoy" });
  await desplazar((await alturaDe(semaforo, 0)) - 150, 1.5);
  await apuntar(p.getByText("Por quebrarse").first(), 0.9);
  await dormir(0.9);
  await foto("02-riesgo");
  await apuntar(p.getByText("Te sobran", { exact: true }).first(), 0.9);
  await dormir(0.6);
  await foto("03-sobrestock");
  await hasta(8.0);

  // Escena 2 (9–19 s): la sugerencia y su porqué.
  await ir(menu("Sugerencias"), () => p.waitForURL("**/sugerencias").then(() => p.waitForSelector(".tabla-sug")), "Un modelo de reposición calcula cuánto comprar");
  await dormir(0.5);
  await desplazar(300, 1.1);
  await dormir(0.8);
  await foto("04-sugerencias");
  const producto = p.locator(".tabla-sug tbody td.prod a", { hasText: "Látex interior" });
  await ir(producto, () => p.waitForSelector("#d-porque"));
  await dormir(1.2);
  await foto("05-detalle");
  const porque = p.locator("#d-porque");
  await desplazar(await alturaDe(porque, 125), 1.4);
  await dormir(1.4);
  await foto("06-porque");
  await desplazar((await alturaDe(porque, 125)) + 230, 1.4);
  await foto("07-datos");
  await hasta(18.6);

  // Escena 3 (19–29 s): una orden por proveedor y la aprobación.
  await ir(menu("Órdenes por aprobar"), () => p.waitForURL("**/abastin").then(() => p.getByRole("button", { name: "Revisar ahora" }).waitFor()), "Revisa y aprueba");
  await dormir(0.4);
  await clic(p.getByRole("button", { name: "Revisar ahora" }));
  const tarjeta = p.locator("section.propuesta", { hasText: "Pinturas del Valle Demo" });
  await tarjeta.waitFor({ timeout: 30000 });
  await dormir(0.3);
  await desplazar((await alturaDe(p.locator("section.propuesta").first(), 125)) - 70, 1.0);
  await dormir(0.5);
  await foto("08-ordenes-por-proveedor");
  const verOc = tarjeta.getByRole("link", { name: "Ver la OC" });
  await desplazar(await alturaDe(verOc, 560), 1.0);
  await dormir(0.3);
  await ir(verOc, () => p.waitForURL(/ordenes\/[0-9a-f-]{36}/).then(() => p.locator(".encabezado h1").waitFor()));
  const urlOrden = p.url().split("?")[0];
  await dormir(0.5);
  await foto("09-borrador");
  await clic(p.locator(".encabezado").getByRole("button", { name: "Aprobar", exact: true }));
  await p.getByText("Aprobaste la OC.").waitFor({ timeout: 30000 });
  await dormir(0.5);
  await foto("10-aprobada");
  await hasta(28.8);

  // Escena 4 (29–42 s): la orden sale por correo (al buzón local) y el proveedor confirma la fecha.
  await poner({ texto: "La orden sale y sabes si se atrasa", nota: NOTA_PREMIUM });
  await dormir(0.5);
  const enviadosAntes = correosDe("oc_proveedor").length;
  await clic(p.getByRole("button", { name: "Enviar al proveedor por correo" }));
  await p.locator(".aviso.exito").waitFor({ timeout: 30000 });
  await dormir(0.4);
  // La espera del trabajador se corta del video.
  pausar();
  const t0 = Date.now();
  while (!(await p.locator(".encabezado .chip", { hasText: "Enviada" }).count())) {
    exigir(Date.now() - t0 < 90000, "El trabajador no envió la orden");
    await p.waitForTimeout(1500);
    await p.goto(urlOrden);
  }
  const enviados = correosDe("oc_proveedor");
  exigir(enviados.length === enviadosAntes + 1, "La orden no quedó en el buzón local");
  const correo = enviados.at(-1);
  exigir(correo.destinatario.endsWith("@abasto.test"), "El destinatario no es sintético");
  await p.waitForFunction(() => Boolean(window.__grabacion));
  await dormir(0.4);
  await seguir();
  await dormir(1.2);
  await foto("11-enviada");
  await poner({ velo: true });
  await dormir(0.35);
  await p.goto(correo.enlaces[0].replace(/^https?:\/\/[^/]+/, BASE));
  await p.getByRole("button", { name: "Confirmar fecha" }).waitFor();
  await p.waitForFunction(() => Boolean(window.__grabacion));
  await poner({ vista: "Así la recibe tu proveedor" });
  await dormir(0.2);
  await poner({ velo: false });
  await dormir(1.2);
  await foto("12-proveedor-fecha");
  // El botón queda sobre los textos superpuestos: se sube un poco la página.
  await desplazar(160, 0.7);
  await clic(p.getByRole("button", { name: "Confirmar fecha" }));
  await p.getByRole("button", { name: "Confirmar fecha" }).waitFor({ state: "hidden", timeout: 30000 }).catch(() => {});
  await dormir(0.5);
  await poner({ velo: true });
  await dormir(0.35);
  await p.goto(urlOrden);
  await p.getByText("Confirmada por Pinturas del Valle Demo").waitFor({ timeout: 30000 });
  await p.waitForFunction(() => Boolean(window.__grabacion));
  await poner({ vista: "" });
  await dormir(0.2);
  await poner({ velo: false });
  await dormir(1.9);
  await foto("13-confirmada");
  await hasta(41.6);

  // Cierre.
  await poner({ texto: "", nota: "" });
  await p.evaluate(([t, n]) => window.__cierre(t, n), ["Conectado a tu sistema. Con tu aprobación.", NOTA_PREMIUM]);
  await dormir(1.9);
  await foto("14-cierre");
  await dormir(1.4);
  const duracion = reloj();
  pausar();
  await cdp.send("Page.stopScreencast");
  await contexto.close();
  exigir(errores.length === 0, `Errores en la página: ${errores.join(" | ")}`);
  return { cuadros, duracion, poster, marcas };
}

/** Pasa los cuadros (con su instante) a un video de cuadros fijos. */
async function codificar(cuadros, duracion, destino) {
  const ffmpeg = spawn(
    buscarFfmpeg(),
    [
      "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "mjpeg", "-i", "pipe:0",
      "-vf", `scale=${ANCHO}:${ALTO}:in_range=full:out_range=limited,format=yuv420p`,
      "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "36", "-deadline", "good", "-cpu-used", "2", "-row-mt", "1", "-g", "100", destino,
    ],
    { stdio: ["pipe", "inherit", "inherit"] },
  );
  const termino = new Promise((listo, falla) => {
    ffmpeg.on("error", falla);
    ffmpeg.on("close", (codigo) => (codigo === 0 ? listo() : falla(new Error(`ffmpeg terminó con ${codigo}`))));
  });
  let i = 0;
  for (let n = 0; n < Math.round(duracion * FPS); n++) {
    while (i + 1 < cuadros.length && cuadros[i + 1].t <= n / FPS) i++;
    if (!ffmpeg.stdin.write(cuadros[i].imagen)) await new Promise((r) => ffmpeg.stdin.once("drain", r));
  }
  ffmpeg.stdin.end();
  await termino;
}

try {
  const estado = await preparar();
  const { cuadros, duracion, poster, marcas } = await grabar(estado);
  mkdirSync(SALIDA, { recursive: true });
  const video = path.join(SALIDA, "recorrido.webm");
  writeFileSync(path.join(SALIDA, "recorrido-poster.jpg"), poster);
  await codificar(cuadros, duracion, video);
  console.log(marcas.map(([n, t]) => `${n} ${t.toFixed(1)} s`).join("\n"));
  console.log(`${video}: ${duracion.toFixed(1)} s, ${(statSync(video).size / 1e6).toFixed(2)} MB, ${cuadros.length} cuadros capturados`);
} finally {
  await navegador.close();
}
