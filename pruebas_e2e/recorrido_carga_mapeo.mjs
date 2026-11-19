// Recorrido de la carga robusta en un navegador real (02 RF-DAT-040 a RF-DAT-046), con el set sintético difícil:
// productos con título, totales y columnas que no son las de la plantilla → la persona elige los campos (usa la propuesta por
// parecido) → revisa "Qué limpiamos" y confirma → la segunda subida del mismo archivo ya trae el mapeo recordado → productos
// casi duplicados: no se fusionan solos, se marcan y se confirma → ventas por mes en CSV Latin-1 → stock en CSV con BOM y una
// columna desconocida. Nada se guarda antes de confirmar: se revisa en /datos que lo cargado no cambió mientras se revisa.
// Uso: con API y web levantadas (infra/local/levantar_abasto_3070.cmd) y la siembra `infra.seeds.prototipo` corrida:
//      CANAL=msedge BASE=http://localhost:3070 node pruebas_e2e/recorrido_carga_mapeo.mjs
import { mkdirSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3070";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "carga_mapeo");
const EMPRESA = process.env.EMPRESA ?? "Repuestos Cordillera de Prueba";
const CARPETA = "docs/datos_prueba/dificiles";
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const paso = (t) => console.log(`ok: ${t}`);

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const errores = [];
const contexto = await navegador.newContext({ viewport: { width: 1360, height: 900 } });
const pagina = await contexto.newPage();
pagina.on("pageerror", (e) => errores.push(String(e)));
const foto = (n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });

await pagina.goto(`${BASE}/entrar-local`);
await pagina.getByRole("button", { name: `Entrar a ${EMPRESA}` }).click();
await pagina.waitForURL("**/inicio", { timeout: 60000 });
await pagina.goto(`${BASE}/datos`);
const productosAntes = async () => {
  const texto = await pagina.locator(".fila-dato", { hasText: "Productos" }).textContent();
  return texto.replace(/\D/g, "");
};
const antes = await productosAntes();

async function subir(nombre, tipo) {
  await pagina.setInputFiles("#archivo", `${CARPETA}/${nombre}`);
  await pagina.selectOption("#tipo-archivo", tipo);
  await pagina.getByRole("button", { name: "Subir y revisar" }).click();
  await pagina.getByRole("heading", { name: `Revisa cómo leí «${nombre}»` }).waitFor({ timeout: 60000 });
}
const confirmar = () => pagina.getByRole("button", { name: "Confirmar y guardar" });
const resultado = (nombre) => pagina.locator(".aviso", { hasText: `«${nombre}»` }).first();

// 1. Productos con columnas desconocidas: la persona elige y usa la propuesta por parecido.
const productos = "01_productos_titulo_y_totales.xlsx";
await subir(productos, "productos");
// Repetible: si una corrida anterior dejó el mapeo recordado, se vuelve a "No usar" para partir como la primera vez.
if ((await pagina.textContent("body")).includes("Como la vez anterior")) {
  for (const col of ["#col-0", "#col-1"]) await pagina.selectOption(col, "");
  await pagina.getByRole("button", { name: "Revisar con estos cambios" }).click();
  await pagina.getByRole("button", { name: "Revisar con estos cambios" }).waitFor();
}
exigir(await confirmar().isDisabled(), "Con campos obligatorios sin columna no se debe poder confirmar");
exigir((await pagina.textContent("body")).includes("Falta elegir la columna de: Código producto, Descripción"), "Debe nombrar lo que falta");
await foto("01-columnas-sin-reconocer");
await pagina.selectOption("#col-0", "codigo_producto");
await pagina.selectOption("#col-1", "descripcion");
const usarUnidad = pagina.getByRole("button", { name: "Usar Unidad" });
if (await usarUnidad.count()) await usarUnidad.click();
else await pagina.selectOption("#col-3", "unidad"); // ya recordada de una corrida anterior
await pagina.getByRole("button", { name: "Revisar con estos cambios" }).click();
await confirmar().waitFor();
const limpieza = await pagina.getByRole("list", { name: "Qué limpiamos" }).textContent();
exigir(limpieza.includes("fila 5") && limpieza.includes("totales") && limpieza.includes("1.234,5"), `Resumen incompleto: ${limpieza}`);
exigir((await pagina.getByRole("region", { name: "Vista previa" }).textContent()).includes("000123"), "La vista previa debe conservar los ceros");
exigir((await productosAntes()) === antes, "Revisar no debe guardar nada");
await foto("02-revision-lista");
await confirmar().click();
await resultado(productos).waitFor({ timeout: 60000 });
exigir((await resultado(productos).textContent()).includes("Guardé 4 filas"), await resultado(productos).textContent());
paso("mapeo elegido, limpieza revisada y productos guardados");

// 2. El mismo archivo otra vez: el mapeo viene recordado.
await subir(productos, "productos");
exigir((await pagina.textContent("body")).includes("Como la vez anterior"), "El mapeo confirmado debe recordarse");
exigir(!(await confirmar().isDisabled()), "Con el mapeo recordado se puede confirmar de una");
await foto("03-mapeo-recordado");
await pagina.getByRole("button", { name: "Descartar" }).click();
await resultado(productos).waitFor();
paso("mapeo recordado y carga descartada");

// 3. Casi duplicados: se proponen y solo se fusionan al marcarlos.
const duplicados = "05_productos_casi_duplicados.xlsx";
await subir(duplicados, "productos");
const casilla = pagina.locator("#dup-ab100");
exigir(!(await casilla.isChecked()), "Un duplicado no debe venir marcado");
await foto("04-duplicados");
await casilla.check();
await pagina.locator("#dup-4567").check();
await pagina.getByRole("button", { name: "Revisar con estos cambios" }).click();
await confirmar().waitFor();
exigir((await pagina.getByRole("list", { name: "Qué limpiamos" }).textContent()).includes("Fusionamos"), "Debe decir qué fusionó");
await confirmar().click();
await resultado(duplicados).waitFor({ timeout: 60000 });
exigir((await resultado(duplicados).textContent()).includes("Aceptado"), await resultado(duplicados).textContent());
paso("duplicados fusionados con confirmación");

// 4. Ventas por mes en CSV Latin-1 con punto y coma.
const mensual = "03_ventas_mensuales_latin1.csv";
await subir(mensual, "ventas");
const usarCantidad = pagina.getByRole("button", { name: "Usar Cantidad" });
if (await usarCantidad.count()) {
  await usarCantidad.click();
  await pagina.getByRole("button", { name: "Revisar con estos cambios" }).click();
}
await confirmar().waitFor();
const texto = await pagina.textContent("body");
exigir(texto.includes("ventas resumidas por mes") && texto.includes("Latin-1"), "Debe leer el CSV Latin-1 como ventas por mes");
await foto("05-ventas-mensuales");
await confirmar().click();
await resultado(mensual).waitFor({ timeout: 60000 });
exigir((await resultado(mensual).textContent()).includes("Aceptado"), await resultado(mensual).textContent());
paso("ventas mensuales");

// 5. Stock en CSV con BOM y una columna que no reconoce: se elige a mano.
const stock = "04_stock_bom_coma.csv";
await subir(stock, "stock");
await pagina.selectOption("#col-2", "stock");
const revisarStock = pagina.getByRole("button", { name: "Revisar con estos cambios" });
if (await revisarStock.count()) await revisarStock.click();
await confirmar().waitFor();
await confirmar().click();
await resultado(stock).waitFor({ timeout: 60000 });
exigir((await resultado(stock).textContent()).includes("Aceptado"), await resultado(stock).textContent());
await foto("06-fin");
paso("stock con columna mapeada a mano");

exigir(errores.length === 0, `Errores en la página: ${errores.join(" | ")}`);
await navegador.close();
console.log("Recorrido de carga con mapeo: todo bien.");
