// Recorrido del comprador digital (05 §3.15, decisión del fundador del 13-11-2026), con API, trabajador y web ya levantados
// (`infra/local/levantar_3040.ps1`): revisión automática del trabajador → propuesta → ajuste con motivo → correo del proveedor →
// «Dale» → correo en el buzón con el PDF y el Excel → OC atrasada con aviso y correo de seguimiento → Abastín en el panel.
// Uso: CANAL=msedge BASE=http://localhost:3040 node pruebas_e2e/recorrido_comprador_digital.mjs
// Preparación de la prueba (no son funciones del producto): con `psql` se deja la empresa sin revisar hoy, para que la pasada
// del trabajador la tome sin esperar al otro día, y se corre la fecha esperada al pasado, para no esperar el plazo del proveedor.
import { execFileSync } from "node:child_process";
import { mkdirSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3040";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "comprador");
const EMPRESA = process.env.EMPRESA ?? "Ferretería Los Aromos de Prueba";
const ESPERA_TRABAJADOR_MS = Number(process.env.ESPERA_TRABAJADOR_MS ?? 12 * 60 * 1000);
const entorno = Object.fromEntries(
  readFileSync(".env", "utf-8")
    .split(/\r?\n/)
    .filter((l) => /^[A-Z0-9_]+=/.test(l))
    .map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1).replace(/^"|"$/g, "")]),
);
const BUZON = entorno.ABASTO_BUZON_DIR;
const correoProveedor = `pedidos.${Date.now()}@abasto.test`;

function sql(consulta) {
  // La consulta va por la entrada estándar: en Windows los argumentos no llegan en UTF-8 (tildes en los nombres).
  const salida = execFileSync(path.join(entorno.ABASTO_PG_BIN, "psql.exe"), [entorno.BD_ADMIN_URL, "-tA", "-v", "ON_ERROR_STOP=1"], {
    input: consulta,
    encoding: "utf-8",
    env: { ...process.env, PGCLIENTENCODING: "UTF8" },
  });
  return salida
    .trim()
    .split(/\r?\n/)
    .filter((l) => !/^(UPDATE|INSERT|DELETE) \d/.test(l))
    .join("\n");
}
const literal = (t) => `'${t.replaceAll("'", "''")}'`;
const correosDelBuzon = () =>
  readdirSync(BUZON)
    .filter((f) => f.endsWith(".eml"))
    .map((f) => readFileSync(path.join(BUZON, f), "latin1"))
    .filter((t) => t.includes(correoProveedor));

mkdirSync(CAPTURAS, { recursive: true });
mkdirSync(BUZON, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const contexto = await navegador.newContext({ viewport: { width: 1360, height: 900 } });
const pagina = await contexto.newPage();
const errores = [];
pagina.on("pageerror", (e) => errores.push(String(e)));
const foto = (n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const paso = (t) => console.log(`ok: ${t}`);
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const texto = async () => (await pagina.textContent("body")) ?? "";
// Espera el aviso de la acción (la URL ya puede traer el `ok=` de la acción anterior).
const esperarAviso = (t) => pagina.locator(".aviso.exito, .aviso.error", { hasText: t }).first().waitFor({ timeout: 60000 });
const avisoOk = async () => (await pagina.locator(".aviso.exito, .aviso.error").first().textContent()) ?? "";

const empresaId = sql(`SELECT id FROM abasto.empresa WHERE nombre_fantasia = ${literal(EMPRESA)}`);
exigir(empresaId, `No existe la empresa ${EMPRESA}`);

// 1. Entra el Administrador y deja la revisión a las 00:00: la empresa queda pendiente de revisar hoy.
await pagina.goto(`${BASE}/entrar-local`);
await pagina.getByRole("button", { name: `Entrar a ${EMPRESA}` }).click();
await pagina.waitForLoadState("networkidle");
await pagina.goto(`${BASE}/abastin`);
await pagina.selectOption("#hora-revision", "0");
await pagina.check('input[name="canal"][value="app"]');
await pagina.getByRole("button", { name: "Guardar", exact: true }).click();
await esperarAviso("cómo apruebas");
exigir(sql(`SELECT abastin_revision_hora FROM abasto.empresa WHERE id = '${empresaId}'`) === "0", "La hora no quedó en 0");
sql(`UPDATE abasto.empresa SET abastin_revision_ultima_en = NULL WHERE id = '${empresaId}'`);
// También las enviadas: una corrida cortada a medias deja su OC en tránsito y el motor ya no propone esos productos.
sql(`UPDATE abasto.orden_compra SET estado = 'anulada', motivo_rechazo = 'Limpieza del recorrido' WHERE empresa_id = '${empresaId}' AND estado IN ('borrador', 'por_aprobar', 'aprobada', 'enviada', 'recepcion_parcial')`);
paso("hora de la revisión guardada desde la bandeja");

// 2. Revisión automática: el trabajador (pasada cada 10 minutos) corre el motor y deja las propuestas.
const inicio = Date.now();
while (sql(`SELECT abastin_revision_ultima_en IS NOT NULL FROM abasto.empresa WHERE id = '${empresaId}'`) !== "t") {
  exigir(Date.now() - inicio < ESPERA_TRABAJADOR_MS, "El trabajador no revisó la empresa a tiempo");
  await pagina.waitForTimeout(15000);
}
const actor = sql(`SELECT actor_tipo FROM abasto.auditoria WHERE empresa_id = '${empresaId}' AND accion = 'abastin.revision_hecha' ORDER BY instante DESC LIMIT 1`);
exigir(actor === "sistema", `La revisión no la hizo el trabajador: ${actor}`);
paso(`el trabajador revisó la empresa en ${Math.round((Date.now() - inicio) / 1000)} s`);

await pagina.goto(`${BASE}/inicio`);
const resumen = (await pagina.locator("#t-abastin-propone").locator("..").locator("p").first().textContent()) ?? "";
exigir(/(1 orden lista|órdenes listas): /.test(resumen), `Resumen en Inicio: ${resumen}`);
await foto("01-inicio-abastin-propone");
paso(`Inicio muestra «${resumen.slice(0, 90)}…»`);

// 3. La bandeja: la primera propuesta, su explicación del motor y un ajuste con motivo.
await pagina.goto(`${BASE}/abastin`);
const tarjeta = pagina.locator("section.propuesta").first();
const titulo = (await tarjeta.locator("h3").textContent()) ?? "";
const numero = titulo.match(/N° (\d+)/)[1];
const ordenId = sql(`SELECT id FROM abasto.orden_compra WHERE empresa_id = '${empresaId}' AND numero = ${numero}`);
exigir(sql(`SELECT origen FROM abasto.orden_compra WHERE id = '${ordenId}'`) === "abastin", "La OC no es de Abastín");
const motor = sql(
  `SELECT count(*) FROM abasto.orden_compra_linea l JOIN abasto.resultado_motor r ON r.id = l.resultado_motor_id WHERE l.orden_compra_id = '${ordenId}' AND l.cantidad <> r.sugerido`,
);
exigir(motor === "0", "Una cantidad propuesta no es la del motor");
await tarjeta.locator("summary").first().click();
exigir((await tarjeta.locator("ol.pasos li").count()) > 0, "La línea no trae la explicación del motor");
const fila = tarjeta.locator("tbody tr").first();
const sugerida = Number(await fila.locator("input[name=cantidad]").inputValue());
await fila.locator("input[name=cantidad]").fill(String(sugerida + 10));
await fila.locator("input[name=motivo]").fill("Viene la temporada alta");
await fila.getByRole("button", { name: "Ajustar" }).click();
await esperarAviso("Ajusté la línea");
await foto("02-bandeja-ajuste");
exigir((await texto()).includes("Ajuste: Viene la temporada alta"), "No se ve el ajuste con su motivo");
paso(`OC N° ${numero}: ajuste de ${sugerida} a ${sugerida + 10} con motivo`);

// 4. Sin correo de pedidos se pide completarlo; con él, «Dale» aprueba y el trabajador envía el PDF y el Excel.
const proveedorId = sql(`SELECT proveedor_id FROM abasto.orden_compra WHERE id = '${ordenId}'`);
sql(`UPDATE abasto.proveedor SET correo_pedidos = NULL WHERE id = '${proveedorId}'`);
await pagina.goto(`${BASE}/abastin`);
const mia = pagina.locator("section.propuesta", { hasText: `OC N° ${numero} ·` });
exigir((await mia.textContent()).includes("Sin correo de pedidos"), "No avisa que falta el correo");
await mia.getByRole("button", { name: "Dale, aprobar y enviar" }).click();
await esperarAviso("no tiene correo de pedidos");
exigir((await avisoOk()).includes("no tiene correo de pedidos"), `Aprobar sin correo: ${await avisoOk()}`);
exigir(sql(`SELECT estado FROM abasto.orden_compra WHERE id = '${ordenId}'`) === "aprobada", "No quedó aprobada");
await foto("03-falta-correo");
await pagina.locator(`#correo-${ordenId}`).fill(correoProveedor);
await pagina.getByRole("button", { name: "Guardar correo" }).first().click();
await esperarAviso("Guardé el correo");
await pagina.locator("section.propuesta", { hasText: `OC N° ${numero} ·` }).getByRole("button", { name: "Enviar al proveedor" }).click();
await esperarAviso("La estoy enviando");
paso(`«Dale»: ${await avisoOk()}`);
const enviado = Date.now();
while (sql(`SELECT estado FROM abasto.orden_compra WHERE id = '${ordenId}'`) !== "enviada") {
  exigir(Date.now() - enviado < 60000, "El trabajador no envió la OC");
  await pagina.waitForTimeout(1000);
}
const [correoOc] = correosDelBuzon();
exigir(correoOc, "No está el correo de la OC en el buzón");
exigir(correoOc.includes(`orden_compra_${numero}.pdf`) && correoOc.includes(`orden_compra_${numero}.xlsx`), "El correo no trae el PDF y el Excel");
paso(`correo en el buzón para ${correoProveedor} con orden_compra_${numero}.pdf y .xlsx`);

// 5. OC atrasada: se corre la fecha esperada al pasado y «Revisar ahora» la marca, avisa y deja el seguimiento listo.
sql(`UPDATE abasto.orden_compra_linea SET fecha_esperada = current_date - 15 WHERE orden_compra_id = '${ordenId}'`);
await pagina.goto(`${BASE}/inicio`);
await pagina.getByRole("button", { name: "Revisar ahora" }).click();
await esperarAviso("Revisé tus datos");
await pagina.goto(`${BASE}/inicio`);
exigir((await texto()).includes(`La OC N° ${numero}`) && (await texto()).includes("está atrasada"), "Inicio no avisa la OC atrasada");
// Los avisos se agrupan por (evento, proceso_id) y el proceso es el día (RF-PLAT-112): si otra corrida de hoy ya dejó un
// oc.atrasada, este suma a ese aviso, que conserva la entidad_id de la primera OC. Por eso se busca por empresa y día.
const avisos = sql(`SELECT count(*) FROM abasto.notificacion WHERE evento = 'oc.atrasada' AND empresa_id = '${empresaId}' AND (entidad_id = '${ordenId}' OR agrupacion_clave = 'seguimiento:' || current_date)`);
exigir(Number(avisos) >= 1, "No se emitió el aviso oc.atrasada");
await foto("04-inicio-atrasada");
await pagina.goto(`${BASE}/abastin#t-seguimiento`);
const seguimiento = pagina.locator("li.atrasada", { hasText: `OC N° ${numero}` });
exigir((await seguimiento.locator("pre.borrador-correo").textContent()).includes("esperábamos recibirla"), "No está el borrador de seguimiento");
await seguimiento.locator("textarea[name=nota]").fill("Lo necesitamos antes del viernes.");
await foto("05-seguimiento");
await seguimiento.getByRole("button", { name: "Enviar al proveedor" }).click();
await esperarAviso("Estoy enviando el seguimiento");
const pedido = Date.now();
while (!correosDelBuzon().some((t) => t.includes("Seguimiento"))) {
  exigir(Date.now() - pedido < 60000, "El seguimiento no llegó al buzón");
  await pagina.waitForTimeout(1000);
}
paso(`aviso oc.atrasada (${avisos}) y correo de seguimiento en el buzón`);

// 6. Abastín en el panel: lista lo que propone con su herramienta (cliente simulado en local) y muestra la actividad.
await pagina.getByRole("button", { name: "Abrir Abastín" }).click();
await pagina.getByRole("tab", { name: "Lo que te propone" }).click();
await pagina.locator(".panel-aba").getByText(/orden lista|órdenes listas|No tengo órdenes nuevas/).first().waitFor();
await pagina.getByRole("tab", { name: "Conversación" }).click();
await pagina.fill("#aba-txt", "¿Qué me propones?");
await pagina.locator(".panel-aba").getByRole("button", { name: "Enviar" }).click();
await pagina.locator(".msg-aba", { hasText: "Abastín simulado" }).last().waitFor();
await foto("06-panel-abastin");
await pagina.keyboard.press("Escape");
await pagina.goto(`${BASE}/abastin`);
exigir((await texto()).includes("Lo que hizo Abastín en los últimos 30 días"), "Falta la actividad");
await foto("07-actividad");
paso("panel de Abastín con la pestaña «Lo que te propone» y la conversación con herramientas; actividad visible");

exigir(errores.length === 0, `Errores en la página: ${errores.join(" | ")}`);
await navegador.close();
console.log("Recorrido completo.");
