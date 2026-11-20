// Recorrido de las entradas del motor que la empresa ingresa a mano (trabajo nocturno del 20-11-2026), con API, trabajador y web
// levantados (`infra/local/levantar_abasto.cmd`) y la siembra `infra.seeds.traslados_local` recién corrida:
// la Administradora calcula → crea una regla de mínimo fijo para A1 (03 RF-MOT-076) → sube dos productos y arma la cadena de
// equivalencias A1 → B1 → C1; la que cerraría el ciclo C1 → A1 se rechaza con la cadena (03 RF-MOT-031.CA4) → cambia un
// parámetro del motor, ve la vista previa con tus datos y confirma (RF-MOT-142); vuelve a la versión anterior → sube una foto de
// stock con la columna Comprometido (02 RF-DAT-110) → la Encargada de Norte no ve las reglas ni la configuración del cálculo
// (matriz de permisos) → la Administradora borra lo que creó, para que el recorrido sea repetible.
// Uso: uv run --env-file .env python -m infra.seeds.traslados_local
//      CANAL=msedge BASE=http://localhost:3010 node pruebas_e2e/recorrido_entradas_motor.mjs
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3010";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "entradas_motor");
const EMPRESA = "Ferretería Red de Prueba";
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const paso = (t) => console.log(`ok: ${t}`);

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const errores = [];

async function entrarComo(quien) {
  const contexto = await navegador.newContext({ viewport: { width: 1360, height: 900 } });
  const pagina = await contexto.newPage();
  pagina.on("pageerror", (e) => errores.push(`${quien}: ${e}`));
  await pagina.goto(`${BASE}/entrar-local`);
  await pagina.getByRole("button", { name: `Entrar a ${EMPRESA} · ${quien}` }).click();
  await pagina.waitForURL("**/inicio", { timeout: 60000 });
  return pagina;
}
const foto = (pagina, n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const aviso = (pagina, t) => pagina.locator(".aviso.exito, .aviso.error, .aviso--error", { hasText: t }).first().waitFor({ timeout: 60000 });
const sinError = async (pagina) => exigir((await pagina.locator(".aviso.error").count()) === 0, await pagina.locator(".aviso.error").first().textContent().catch(() => ""));
const textoDe = (pagina) => pagina.locator("main").textContent();

async function subir(pagina, nombre, tipo, contenido) {
  const ruta = path.join(CAPTURAS, nombre);
  writeFileSync(ruta, contenido, "utf8");
  await pagina.goto(`${BASE}/datos`);
  await pagina.setInputFiles("#archivo", ruta);
  await pagina.selectOption("#tipo-archivo", tipo);
  await pagina.getByRole("button", { name: "Subir y revisar" }).click();
  await pagina.getByRole("heading", { name: `Revisa cómo leí «${nombre}»` }).waitFor({ timeout: 60000 });
  await pagina.getByRole("button", { name: "Confirmar y guardar" }).click();
  const resultado = pagina.locator(".aviso", { hasText: `«${nombre}»` }).first();
  await resultado.waitFor({ timeout: 60000 });
  return resultado.textContent();
}

// 1. La Administradora calcula: hay corrida, así que un cambio de configuración pedirá su vista previa.
const ana = await entrarComo("Administradora");
await ana.goto(`${BASE}/sugerencias`);
await ana.getByRole("button", { name: /^(Calcular|Recalcular)$/ }).click();
await ana.waitForLoadState("networkidle");
paso("cálculo hecho");

// 2. Reglas del cálculo: sin reglas propias, todo viene de la recomendación; crea un mínimo fijo para A1.
await ana.goto(`${BASE}/configuracion`);
await ana.getByRole("link", { name: "Reglas del cálculo" }).click();
await ana.waitForURL("**/configuracion/politicas");
exigir((await textoDe(ana)).includes("Todavía no tienes reglas propias"), "Sin reglas debe decir que todo viene de la recomendación");
await ana.selectOption("#alcance", "producto");
await ana.fill("#codigo", "A1");
await ana.selectOption("#modo", "minimo_fijo");
await ana.fill("#minimo_fijo", "40");
await ana.fill("#motivo", "Stock pactado con el cliente grande");
await ana.getByRole("button", { name: "Guardar regla" }).click();
await aviso(ana, "Guardé la regla");
await sinError(ana);
const regla = ana.getByRole("region", { name: "Reglas del cálculo" }).locator("tr", { hasText: "Stock pactado" });
exigir((await regla.textContent()).includes("mínimo fijo 40 u"), `La regla no muestra su mínimo: ${await regla.textContent()}`);
// Una regla mal formada se rechaza con el mensaje del campo (RF-MOT-076.CA2).
await ana.selectOption("#alcance", "empresa");
await ana.fill("#csl_objetivo", "0,999");
await ana.fill("#motivo", "demasiado");
await ana.getByRole("button", { name: "Guardar regla" }).click();
await aviso(ana, "El nivel de servicio debe estar entre 0,50 y 0,995.");
await foto(ana, "01-reglas");
paso("regla de mínimo fijo para A1 creada; un nivel de servicio fuera de rango se rechaza");

// 3. Dos productos nuevos y la cadena A1 → B1 → C1; la que cerraría el ciclo se rechaza con la cadena.
const productos = await subir(ana, "productos_equivalencias.csv", "productos", "SKU;Glosa;Costo;Proveedor\nB1;Producto B;1000;PV1\nC1;Producto C;1000;PV1\n");
exigir(productos.includes("Guardé 2 filas"), `La planilla de productos no se guardó: ${productos}`);
await ana.goto(`${BASE}/configuracion`);
await ana.getByRole("link", { name: "Equivalencias de productos" }).click();
await ana.waitForURL("**/configuracion/equivalencias");
for (const [antiguo, nuevo] of [["A1", "B1"], ["B1", "C1"]]) {
  await ana.fill("#antiguo", antiguo);
  await ana.fill("#nuevo", nuevo);
  await ana.getByRole("button", { name: "Guardar equivalencia" }).click();
  await aviso(ana, `Guardé que ${nuevo} reemplaza a ${antiguo}.`);
}
await ana.fill("#antiguo", "C1");
await ana.fill("#nuevo", "A1");
await ana.getByRole("button", { name: "Guardar equivalencia" }).click();
await aviso(ana, "cierra un ciclo (C1 → A1 → B1 → C1)");
const tabla = ana.getByRole("region", { name: "Equivalencias de productos" });
exigir((await tabla.locator("tr", { hasText: "Se aplica" }).count()) === 2, "Las dos equivalencias deben aplicarse");
exigir((await ana.getByText("REEMPLAZO_CICLO").count()) === 0, "Sin ciclo no debe aparecer REEMPLAZO_CICLO");
await foto(ana, "02-equivalencias");
paso("cadena A1 → B1 → C1 guardada; C1 → A1 rechazada porque cierra un ciclo");

// 4. Configuración del cálculo: cambia la cobertura mínima de cada pedido, ve la vista previa y confirma.
await ana.goto(`${BASE}/configuracion`);
await ana.getByRole("link", { name: "Configuración del cálculo" }).click();
await ana.waitForURL("**/configuracion/motor");
const versionAntes = Number((await ana.getByRole("heading", { name: /^Parámetros/ }).textContent()).match(/versión (\d+)/)?.[1] ?? 0);
const lote = await ana.inputValue("#lote_cobertura_dias_habiles");
const nuevoLote = lote === "10" ? "12" : "10";
await ana.fill("#lote_cobertura_dias_habiles", nuevoLote);
await ana.getByRole("button", { name: "Probar cambios" }).click();
await ana.getByRole("heading", { name: "Vista previa del cambio" }).waitFor({ timeout: 60000 });
const previa = await ana.locator("section", { has: ana.getByRole("heading", { name: "Vista previa del cambio" }) }).textContent();
exigir(previa.includes(`${lote} → ${nuevoLote}`) && previa.includes("Monto sugerido hoy") && previa.includes("Quiebres esperados al año"), `Vista previa incompleta: ${previa}`);
await foto(ana, "03-vista-previa");
await ana.fill("#motivo", "Pedidos que cubran más días");
await ana.getByRole("button", { name: "Confirmar" }).click();
await aviso(ana, `Guardé la versión ${versionAntes + 1} de la configuración`);
await sinError(ana);
exigir((await ana.inputValue("#lote_cobertura_dias_habiles")) === nuevoLote, "El parámetro vigente debe ser el confirmado");
const historial = ana.locator("section", { has: ana.getByRole("heading", { name: "Historial" }) });
exigir((await historial.textContent()).includes("Pedidos que cubran más días"), "El historial debe mostrar el motivo");
paso(`versión ${versionAntes + 1}: cobertura mínima ${lote} → ${nuevoLote} días hábiles, confirmada después de la vista previa`);

// Vuelve a la versión anterior: crea una versión nueva que la copia, también con su vista previa.
await historial.locator("li", { hasText: `Versión ${versionAntes} ` }).getByRole("button", { name: "Volver a esta versión" }).click();
await ana.getByRole("heading", { name: "Vista previa del cambio" }).waitFor({ timeout: 60000 });
await ana.fill("#motivo", "Mejor como estaba");
await ana.getByRole("button", { name: "Confirmar" }).click();
await aviso(ana, `Guardé la versión ${versionAntes + 2} de la configuración`);
exigir((await ana.inputValue("#lote_cobertura_dias_habiles")) === lote, "Volver a la versión anterior debe dejar su valor");
exigir((await historial.textContent()).includes(`vuelta a la versión ${versionAntes}: Mejor como estaba`), "El motivo de la vuelta no aparece");
await foto(ana, "04-historial");
paso(`versión ${versionAntes + 2}: vuelta a la versión ${versionAntes}`);

// 5. Stock con la columna Comprometido.
const stock = await subir(ana, "stock_comprometido.csv", "stock", `Producto;Local;Existencia;Comprometido\nA1;;30;5\n`);
exigir(stock.includes("Guardé 1 fila"), `La foto de stock con comprometido no se guardó: ${stock}`);
paso("foto de stock con la columna Comprometido guardada");

// 6. La Encargada de Norte no ve las reglas ni la configuración del cálculo.
const elsa = await entrarComo("Encargada de Norte");
await elsa.goto(`${BASE}/configuracion/politicas`);
exigir((await textoDe(elsa)).includes("Las reglas del cálculo las ven los Administradores y Compradores"), "La Encargada no debe ver las reglas");
await elsa.goto(`${BASE}/configuracion/motor`);
exigir((await textoDe(elsa)).includes("La configuración del cálculo la ven los Administradores y Compradores"), "La Encargada no debe ver la configuración");
exigir((await elsa.getByRole("button", { name: "Probar cambios" }).count()) === 0, "La Encargada no debe poder probar cambios");
paso("la Encargada de Norte no ve las reglas ni la configuración del cálculo");

// 7. Deja todo como estaba: borra la regla y las equivalencias.
await ana.goto(`${BASE}/configuracion/politicas`);
await ana.getByRole("button", { name: "Borrar la regla de A1 Producto A" }).click();
await aviso(ana, "Borré la regla.");
await ana.goto(`${BASE}/configuracion/equivalencias`);
for (const codigo of ["A1", "B1"]) {
  const boton = ana.getByRole("button", { name: `Borrar la equivalencia de ${codigo}` });
  await boton.click();
  await boton.waitFor({ state: "detached", timeout: 60000 });
}
exigir((await textoDe(ana)).includes("Todavía no hay equivalencias"), "Las equivalencias deben quedar borradas");
paso("reglas y equivalencias borradas");

exigir(errores.length === 0, `Errores en la página: ${errores.join(" | ")}`);
await navegador.close();
console.log("Recorrido completo.");
