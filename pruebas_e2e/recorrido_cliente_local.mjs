// Recorrido de un cliente nuevo en un navegador real: registro, enlace del correo que deja dentro, «Tu negocio», bienvenida,
// Inicio con la lista de pasos, carga, Inicio con cálculo, sugerencias con selección y
// filtros, ciclo completo de una orden (edición, aprobación, envío y recepción parcial y total), indicadores, Abastín con sus
// conversaciones guardadas, recuperación de contraseña, invitación aceptada y menú según el rol.
// Uso: BASE=http://localhost:3020 CAPTURAS=<carpeta> node pruebas_e2e/recorrido_cliente_local.mjs
// Abastín responde con el cliente simulado de ambiente local (ABASTO_ABASTIN_SIMULADO=1): el recorrido no llama a la API real.
import { mkdirSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3020";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas");
const CARPETA = "docs/datos_prueba/ferreteria_los_aromos";
const sello = Date.now();
const correo = `cliente-${sello}@ejemplo.cl`;
const clave = `Prueba-larga-${sello}-x`;
const claveNueva = `Otra-clave-${sello}-y`;
const correoEquipo = `equipo-${sello}@abasto.test`;
const claveEquipo = `Equipo-largo-${sello}-z`;

mkdirSync(CAPTURAS, { recursive: true });
// Sin navegadores de Playwright descargados se puede usar el instalado: CANAL=msedge o CANAL=chrome.
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const errores = [];
async function nuevaPagina() {
  const contexto = await navegador.newContext({ viewport: { width: 1360, height: 900 } });
  const p = await contexto.newPage();
  p.on("console", (m) => { if (m.type() === "error") errores.push(m.text()); });
  p.on("pageerror", (e) => errores.push(String(e)));
  return p;
}
let pagina = await nuevaPagina();
const foto = (nombre) => pagina.screenshot({ path: path.join(CAPTURAS, `${nombre}.png`), fullPage: true });
const paso = (t) => console.log(`ok: ${t}`);
const exigir = (condicion, mensaje) => { if (!condicion) throw new Error(mensaje); };
const menu = async () => (await pagina.locator("nav.lateral .menu a").allTextContents()).map((t) => t.trim());
const estadoOrden = async () => (await pagina.textContent(".encabezado .chip")).trim();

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

// 1. Registro, verificación (el enlace deja a la persona dentro), «Tu negocio» en una pantalla y la bienvenida.
await pagina.goto(`${BASE}/registro`);
await pagina.fill("#nombre", "Dueña Prueba");
await pagina.fill("#correo", correo);
await pagina.fill("#clave", clave);
await pagina.check("input[name=terminos]");
await foto("01-crear-cuenta");
await pagina.click("button[type=submit]:has-text('Crear cuenta')");
await pagina.waitForURL("**/verificar-correo");
exigir((await pagina.textContent("main")).includes(correo), "Revisa tu correo nombra el correo al que se envió");
await foto("02-revisa-correo");
await pagina.click("text=Confirmar mi correo");
// Con la sesión abierta, el enlace del correo sigue directo a «Tu negocio».
await pagina.waitForURL("**/crear-empresa");
paso("correo verificado y dentro");
await foto("03-tu-negocio");
// Sin rubro no se crea: el error sale junto al campo y lo escrito se conserva.
await pagina.fill("#empresa", `Ferretería Los Aromos ${sello % 10000}`);
await pagina.click("button:has-text('Crear mi empresa')");
await pagina.waitForTimeout(500);
exigir(pagina.url().includes("/crear-empresa"), "Sin rubro no se crea la empresa");
await pagina.click("label.negocio-rubro:has-text('Ferretería')");
await pagina.click("button:has-text('Crear mi empresa')");
await pagina.waitForURL("**/arranque");
paso("empresa creada");
await foto("04-bienvenida");
await pagina.click("label.bienvenida__opcion:has-text('Quedarme sin stock')");
await pagina.click("button:has-text('Ir a mi Inicio')");
await pagina.waitForURL("**/inicio");
paso("bienvenida respondida");

// 2. Inicio vacío: Abastín con los pasos que faltan, sin ceros ni guiones.
await pagina.waitForSelector("text=Deja lista tu empresa");
const textoInicio = await pagina.textContent("main");
exigir(/Te faltan? \d+ pasos?/.test(textoInicio), "Abastín dice cuántos pasos faltan");
// Sin la rama del ejemplo no se promete un ejemplo: el botón principal es subir las planillas.
exigir(!textoInicio.includes("ejemplo de tu rubro"), "Inicio no ofrece un ejemplo que todavía no existe");
exigir(textoInicio.includes("2 de 4"), "El avance cuenta 4 pasos");
exigir(!textoInicio.includes("Todavía no hay cálculo"), "Inicio vacío sin «Todavía no hay cálculo»");
await foto("05-inicio-vacio");
// Enganche: cuando se una cliente/alta-ejemplo, vuelve el paso del ejemplo con BotonEjemplo (sin contar en el avance).
await pagina.click("a.boton--primario:has-text('Subir mis planillas')");
await pagina.waitForURL("**/datos");
paso("Inicio con la lista de pasos");

await pagina.setInputFiles("#archivo", ["1_proveedores", "2_productos", "3_ventas", "4_stock"].map((n) => `${CARPETA}/${n}.xlsx`));
// Cada archivo se revisa antes de guardarse (02 RF-DAT-044): el tipo sale del nombre y las columnas son las de la plantilla.
for (let i = 0; i < 4; i++) {
  await pagina.getByRole("button", { name: "Subir y revisar" }).click();
  await pagina.getByRole("button", { name: "Confirmar y guardar" }).click({ timeout: 60000 });
}
await pagina.waitForSelector("button:has-text('Calcular y ver Inicio')", { timeout: 60000 });
await foto("06-carga");
await pagina.click("button:has-text('Calcular y ver Inicio')");
await pagina.waitForURL("**/inicio");
await pagina.waitForSelector(".luz");
await foto("07-inicio");
paso("carga y cálculo");
exigir((await menu()).includes("Configuración") && (await menu()).includes("Cargas"), "El Administrador debe ver todo el menú");

// 2. Sugerencias: filtros por semáforo y proveedor, y selección parcial hacia la orden.
await pagina.click("a:has-text('Ver qué comprar')");
await pagina.waitForSelector("table");
await foto("08-sugerencias");
await pagina.selectOption("#f-sem", "riesgo");
// La primera insignia de cada producto es su semáforo; después pueden venir la temporada o el modelo.
const semaforos = () => pagina.locator(".tabla-sug tbody td.prod .chip:first-of-type").allTextContents();
const chips = await semaforos();
exigir(chips.length > 0 && chips.every((c) => c === "Riesgo de quiebre"), `Filtro de semáforo: ${chips}`);
await pagina.selectOption("#f-sem", "sobrestock");
exigir((await semaforos()).every((c) => c === "Sobrestock"), "Filtro de sobrestock");
await pagina.selectOption("#f-sem", "");
// El proveedor con más productos por comprar: el filtro deja solo los suyos.
const casillas = pagina.locator(".tabla-sug tbody input[type=checkbox]:not([disabled])");
let proveedor = "";
let disponibles = 0;
for (const opcion of (await pagina.locator("#f-prov option").allTextContents()).slice(1)) {
  await pagina.selectOption("#f-prov", opcion);
  const n = await casillas.count();
  if (n > disponibles) [proveedor, disponibles] = [opcion, n];
}
await pagina.selectOption("#f-prov", proveedor);
// El proveedor va bajo el nombre del producto (la tabla agrupa columnas para caber sin desplazarse).
const deProveedor = await pagina.locator(".tabla-sug tbody tr td.prod > div.sec").allTextContents();
exigir(deProveedor.length > 0 && deProveedor.every((p) => p === proveedor), "Filtro de proveedor");
exigir(disponibles >= 2, "Se necesitan dos productos con compra del mismo proveedor");
await casillas.nth(0).check();
await casillas.nth(1).check();
await pagina.waitForSelector("text=2 elegidos");
await foto("09-seleccion");
paso(`filtros y selección (${disponibles} disponibles de ${proveedor})`);
await pagina.click("button:has-text('Crear OC con los elegidos')");
await pagina.waitForURL(/ordenes\/[0-9a-f-]{36}/);
const urlOrden = pagina.url();
exigir((await pagina.locator("table tbody tr").count()) === 2, "La orden debe traer solo las dos elegidas");
exigir((await estadoOrden()) === "Borrador", "La orden nace en borrador");
paso("orden con selección parcial");

// 3. Ciclo de la orden: editar, pedir aprobación, aprobar, enviar y recibir en dos veces.
const fila = () => pagina.locator("table tbody tr").first();
const actual = Number(await fila().locator("input[name=cantidad]").inputValue());
await fila().locator("input[name=cantidad]").fill(String(actual + 5));
await fila().locator("input[name=motivo]").fill("");
await fila().locator("button:has-text('Guardar')").click();
await pagina.waitForSelector(".aviso.error");
exigir((await pagina.textContent(".aviso.error")).includes("por qué"), "Apartarse de lo sugerido pide motivo");
await fila().locator("input[name=cantidad]").fill(String(actual + 5));
await fila().locator("input[name=motivo]").fill("Viene una oferta");
await fila().locator("button:has-text('Guardar')").click();
await pagina.waitForSelector("text=Guardé la línea.");
await foto("10-orden-editada");
await pagina.click("button:has-text('Pedir aprobación')");
await pagina.waitForSelector("text=La OC quedó esperando aprobación.");
exigir((await estadoOrden()) === "Por aprobar", "Pedir aprobación");
await pagina.click(".encabezado button:has-text('Aprobar')");
await pagina.waitForSelector("text=Aprobaste la OC.");
exigir((await estadoOrden()) === "Aprobada", "Aprobar");
await pagina.selectOption("#medio", "pdf");
await pagina.click("button:has-text('Marcar como enviada')");
await pagina.waitForSelector("text=La OC quedó enviada");
exigir((await estadoOrden()) === "Enviada", "Enviar");
await foto("11-orden-enviada");
await pagina.locator("section.tarjeta input[type=number]").first().fill("1");
await pagina.click("button:has-text('Guardar recepción')");
await pagina.waitForSelector("text=La OC queda: Recepción parcial");
exigir((await estadoOrden()) === "Recepción parcial", "Recepción parcial");
// Enviada, la orden ya no se edita: el producto nombra la fila (th) y «En camino» es la quinta celda de datos.
const enCamino = await fila().locator("td").nth(4).textContent();
exigir(Number(enCamino.replace(/\./g, "").replace(",", ".")) === actual + 4, `En camino tras la recepción parcial: ${enCamino}`);
await foto("12-recepcion-parcial");
await pagina.click("button:has-text('Guardar recepción')");
await pagina.waitForSelector("text=La OC queda: Cerrada");
exigir((await estadoOrden()) === "Cerrada", "Recepción total");
await foto("13-orden-cerrada");
paso("orden editada, aprobada, enviada y recibida en dos partes");

await pagina.goto(`${BASE}/sugerencias`);
await pagina.click("table tbody td.prod a");
await pagina.waitForURL(/sugerencias\/[0-9a-f-]{36}/);
await pagina.waitForSelector("#d-porque");
await pagina.click("button:has-text('Ajustar')");
await pagina.selectOption("#motivo", "Falta de caja");
await pagina.click("button:has-text('Guardar ajuste')");
await pagina.waitForTimeout(1200);
await foto("14-detalle");

// 4. Abastín guarda la conversación y la retoma desde la pestaña Historial.
await pagina.click("button:has-text('Preguntar a Abastín')");
await pagina.click(".sugeridas button");
// El saludo va aparte (.panel-aba__saludo): la primera respuesta es el primer globo de Abastín (.msg-aba).
await pagina.waitForSelector(".panel-aba .msg-aba >> nth=0");
const respuesta = await pagina.locator(".panel-aba .msg-aba").nth(0).textContent();
exigir(respuesta.includes("Abastín simulado"), `Respuesta inesperada: ${respuesta}`);
await pagina.fill("#aba-txt", "¿Y qué pasa con el tránsito?");
await pagina.click(".panel-aba button:has-text('Enviar')");
await pagina.waitForSelector(".panel-aba .msg-aba >> nth=1");
await foto("15-abastin");
await pagina.click(".panel-aba [role=tab]:has-text('Historial')");
await pagina.waitForSelector(".panel-aba .link-boton");
exigir((await pagina.locator(".panel-aba .link-boton").count()) === 1, "Una conversación guardada");
await foto("16-abastin-conversaciones");
await pagina.click(".panel-aba button:has-text('Nueva conversación')");
exigir((await pagina.locator(".panel-aba .msg.yo").count()) === 0, "Nueva conversación vacía");
await pagina.click(".panel-aba [role=tab]:has-text('Historial')");
await pagina.click(".panel-aba .link-boton");
await pagina.waitForSelector(".panel-aba .msg.yo >> nth=1");
exigir((await pagina.locator(".panel-aba .msg.yo").count()) === 2, "La conversación retomada trae sus dos preguntas");
exigir(!(await pagina.textContent(".panel-aba .meta")).includes("Uso de IA"), "El panel no muestra el uso de IA ni dólares al cliente");
paso("Abastín guarda y retoma conversaciones");
await pagina.click(".panel-aba header button");

// 5. Indicadores: seis a la vista (la tarjeta A/B se esconde mientras el cálculo no clasifique), y cada «Faltan datos» con
// un botón que dice el siguiente paso.
await pagina.goto(`${BASE}/indicadores`);
exigir((await pagina.locator("[data-indicador]").count()) === 6, "Seis indicadores (sin la tarjeta A/B)");
const faltan = await pagina.locator("[data-indicador]:has(.chip:has-text('Faltan datos'))").count();
exigir(faltan === 2, `Indicadores con faltan datos: ${faltan}`);
exigir((await pagina.locator("[data-indicador]:has(.chip:has-text('Faltan datos')) a.btn").count()) === faltan, "Cada «Faltan datos» trae su botón");
exigir((await pagina.locator("[data-indicador=dias_inventario] .cifra").count()) === 1, "Días de inventario calculado");
await foto("17-indicadores");
paso("indicadores");

// 6. Invitación: el Administrador invita; en local, el enlace del buzón se muestra en la pantalla del equipo.
await pagina.goto(`${BASE}/configuracion`);
await pagina.fill("#correo", correoEquipo);
await pagina.selectOption("#funcion", "comprador");
await pagina.click("button:has-text('Invitar')");
await pagina.waitForSelector("text=Invitación pendiente");
let enlaceInvitacion = null;
for (let i = 0; i < 20 && !enlaceInvitacion; i++) {
  await pagina.waitForTimeout(1000);
  await pagina.reload();
  enlaceInvitacion = await pagina.locator("a:has-text('enlace de la invitación')").getAttribute("href", { timeout: 1000 }).catch(() => null);
}
exigir(enlaceInvitacion, "El enlace de la invitación no llegó al buzón");
await foto("18-configuracion");
paso("invitación creada");
await salir();

// 7. Recuperar la contraseña con el enlace que en local se muestra en pantalla.
await pagina.click("text=¿Olvidaste tu contraseña?");
await pagina.waitForURL("**/recuperar");
await pagina.fill("#correo", correo);
await pagina.click("button:has-text('Enviarme el enlace')");
await pagina.waitForURL("**/recuperar?enviado=1");
await foto("19-recuperar");
await pagina.click("text=Crear mi contraseña nueva");
await pagina.waitForURL("**/restablecer?token=**");
await pagina.fill("#clave", claveNueva);
await pagina.fill("#repetida", "no-coincide-123456");
await pagina.click("button:has-text('Guardar contraseña')");
await pagina.waitForSelector("text=no coinciden");
await pagina.fill("#clave", claveNueva);
await pagina.fill("#repetida", claveNueva);
await foto("20-restablecer");
await pagina.click("button:has-text('Guardar contraseña')");
await pagina.waitForURL("**/entrar?restablecida=1");
await entrar(correo, clave);
exigir(pagina.url().includes("/entrar"), "La contraseña vieja ya no sirve");
await entrar(correo, claveNueva);
exigir(pagina.url().includes("/inicio"), `Entrar con la contraseña nueva: ${pagina.url()}`);
paso("contraseña recuperada");
await salir();

// 8. Aceptar la invitación: la persona crea su cuenta desde el enlace y se une como Comprador.
pagina = await nuevaPagina();
await pagina.goto(enlaceInvitacion);
await pagina.waitForSelector("text=Te invitaron a");
await foto("21-invitacion");
await pagina.click("button:has-text('Crear mi cuenta')");
await pagina.waitForURL("**/registro?correo=**");
exigir((await pagina.inputValue("#correo")) === correoEquipo, "El correo de la invitación viene listo");
await pagina.fill("#nombre", "Carla Compras");
await pagina.fill("#clave", claveEquipo);
await pagina.check("input[name=terminos]");
await pagina.click("button[type=submit]:has-text('Crear cuenta')");
await pagina.waitForURL("**/verificar-correo");
await pagina.click("text=Confirmar mi correo");
// El enlace deja la sesión abierta y vuelve a la invitación pendiente, sin pasar por /entrar.
await pagina.waitForURL("**/invitacion/**");
await pagina.click("button:has-text('Unirme a')");
await pagina.waitForURL("**/inicio**");
await foto("22-comprador-inicio");
const menuComprador = await menu();
exigir(!menuComprador.includes("Configuración") && menuComprador.includes("Cargas") && menuComprador.includes("Órdenes de compra"), `Menú del Comprador: ${menuComprador}`);
await pagina.goto(urlOrden);
exigir((await pagina.locator("button:has-text('Aprobar')").count()) === 0, "El Comprador no ve Aprobar");
paso("invitación aceptada; menú de Comprador");
await salir();

// 9. El Administrador cambia el rol a Encargado de la sucursal; su menú se achica.
await entrar(correo, claveNueva);
await pagina.goto(`${BASE}/configuracion`);
await pagina.selectOption("select[id^=rol-]", "encargado_sucursal");
await pagina.click("button:has-text('Cambiar rol')");
await pagina.waitForSelector("text=Cambié el rol.");
await salir();
// Una contraseña incorrecta en /entrar: el error sale junto al campo y no entra (el alta nueva ya no pasa por /entrar).
await entrar(correoEquipo, "clave-incorrecta-123456");
await pagina.waitForSelector(".error-campo");
exigir(pagina.url().includes("/entrar"), "Con la contraseña incorrecta no se entra");
paso("contraseña incorrecta rechazada");
await entrar(correoEquipo, claveEquipo);
await pagina.waitForURL("**/inicio**");
const menuEncargado = await menu();
exigir(!menuEncargado.includes("Configuración") && !menuEncargado.includes("Cargas") && menuEncargado.includes("Órdenes de compra"), `Menú del Encargado: ${menuEncargado}`);
await pagina.goto(`${BASE}/sugerencias`);
exigir((await pagina.locator("button:has-text('Recalcular')").count()) === 0, "El Encargado no recalcula");
exigir((await pagina.locator("button:has-text('Crear OC')").count()) === 0, "El Encargado no arma órdenes");
await foto("23-encargado-sugerencias");
paso("menú de Encargado");
await salir();
await pagina.goto(`${BASE}/inicio`);
await pagina.waitForURL("**/entrar");
paso("salida real");
await pagina.setViewportSize({ width: 390, height: 800 });
await foto("24-entrar-movil");
await navegador.close();
console.log(errores.length ? `errores de consola:\n${errores.join("\n")}` : "sin errores de consola");
