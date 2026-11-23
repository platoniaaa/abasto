// Recorrido de la confirmación del proveedor (04 RF-COM-025 y RF-COM-026, 05 RF-ABA-147; decisión del fundador del 18-11-2026),
// con API, trabajador y web levantados (`infra/local/levantar_abasto_3050.cmd`): el dueño aprueba la OC → el trabajador manda el
// correo con el enlace firmado → el proveedor, sin cuenta, confirma la fecha → marca «despachado» → Abastín avisa al dueño por
// WhatsApp (simulado) y la OC muestra «en camino». La misma acción no se puede repetir y el enlace no muestra más que la OC.
// Uso: CANAL=msedge BASE=http://localhost:3050 node pruebas_e2e/recorrido_proveedor_confirma.mjs
// Preparación (no son funciones del producto): con `psql` se anulan las OC abiertas de corridas anteriores, se pone un correo de
// pedidos único y el canal `correo` a los proveedores de la empresa y el canal de avisos del dueño en WhatsApp.
import { execFileSync } from "node:child_process";
import { mkdirSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3050";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "proveedor");
const EMPRESA = process.env.EMPRESA ?? "Ferretería Los Aromos de Prueba";
const entorno = Object.fromEntries(
  readFileSync(".env", "utf-8")
    .split(/\r?\n/)
    .filter((l) => /^[A-Z0-9_]+=/.test(l))
    .map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1).replace(/^"|"$/g, "")]),
);
const BUZON = entorno.ABASTO_BUZON_DIR;
const correoProveedor = `pedidos.conf.${Date.now()}@abasto.test`;

function sql(consulta) {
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
/** Los registros `.json` del buzón local con el destinatario del proveedor: traen los enlaces del correo. */
const correosDelProveedor = () =>
  readdirSync(BUZON)
    .filter((f) => f.endsWith(".json"))
    .map((f) => JSON.parse(readFileSync(path.join(BUZON, f), "utf-8")))
    .filter((r) => r.destinatario === correoProveedor);
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const paso = (t) => console.log(`ok: ${t}`);

mkdirSync(CAPTURAS, { recursive: true });
mkdirSync(BUZON, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const dueno = await (await navegador.newContext({ viewport: { width: 1360, height: 900 } })).newPage();
// El proveedor abre el enlace en otro navegador, sin sesión.
const proveedor = await (await navegador.newContext({ viewport: { width: 420, height: 900 } })).newPage();
const errores = [];
for (const p of [dueno, proveedor]) p.on("pageerror", (e) => errores.push(String(e)));
const foto = (p, n) => p.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const esperarAviso = (p, t) =>
  p.locator(".aviso.exito, .aviso.error, .aviso--exito, .aviso--error", { hasText: t }).first().waitFor({ timeout: 60000 });

const empresaId = sql(`SELECT id FROM abasto.empresa WHERE nombre_fantasia = ${literal(EMPRESA)}`);
exigir(empresaId, `No existe la empresa ${EMPRESA}`);
sql(`UPDATE abasto.orden_compra SET estado = 'anulada', motivo_rechazo = 'Limpieza del recorrido', aprobacion_token_hash = NULL, aprobacion_token_vence_en = NULL WHERE empresa_id = '${empresaId}' AND estado IN ('borrador', 'por_aprobar', 'aprobada', 'enviada', 'recepcion_parcial')`);
sql(`UPDATE abasto.proveedor SET correo_pedidos = ${literal(correoProveedor)}, canal_pedido = 'correo' WHERE empresa_id = '${empresaId}'`);
sql(`UPDATE abasto.empresa SET abastin_canal_aprobacion = 'whatsapp', abastin_aprobadores = NULL, abastin_monto_maximo_clp = NULL WHERE id = '${empresaId}'`);
// WhatsApp es de Premium y Corporativo (decisión del fundador del 18-11-2026): sin eso `aprobacion.leer` rige `app` y Abastín no avisa
// por WhatsApp. El recorrido corre en Premium y vuelve al plan de antes, como `recorrido_aprobacion_whatsapp.mjs`.
const planAntes = sql(`SELECT plan_id FROM abasto.plan_asignado WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
sql(`UPDATE abasto.plan_asignado SET plan_id = (SELECT id FROM app.plan_vigente('pago')) WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);

// 1. El dueño revisa y aprueba la primera propuesta con «Dale».
await dueno.goto(`${BASE}/entrar-local`);
await dueno.getByRole("button", { name: `Entrar a ${EMPRESA}` }).click();
await dueno.waitForLoadState("networkidle");
await dueno.goto(`${BASE}/abastin`);
await dueno.getByRole("button", { name: "Revisar ahora" }).click();
await esperarAviso(dueno, "Revisé tus datos");
const tarjeta = dueno.locator("section.propuesta").first();
await tarjeta.waitFor({ timeout: 30000 });
const numero = ((await tarjeta.locator("h3").textContent()) ?? "").match(/OC N° (\d+)/)?.[1];
exigir(numero, "No encuentro la propuesta en la bandeja");
const ordenId = sql(`SELECT id FROM abasto.orden_compra WHERE empresa_id = '${empresaId}' AND numero = ${numero}`);
exigir(correosDelProveedor().length === 0, "Salió un correo al proveedor antes de aprobar");
await tarjeta.getByRole("button", { name: "Dale, aprobar y enviar" }).click();
await esperarAviso(dueno, `OC N° ${numero}`);
paso(`OC N° ${numero} aprobada`);

// 2. El trabajador manda el correo de la OC con el enlace firmado del proveedor.
const desde = Date.now();
while (sql(`SELECT estado FROM abasto.orden_compra WHERE id = '${ordenId}'`) !== "enviada") {
  exigir(Date.now() - desde < 90000, "El trabajador no envió la OC");
  await dueno.waitForTimeout(1000);
}
const [registro] = correosDelProveedor();
exigir(registro, "No está el correo de la OC en el buzón");
const enlace = registro.enlaces.find((e) => /\/proveedor\/[\w-]+\.[\w-]+$/.test(e));
exigir(enlace, `El correo no trae el enlace del proveedor: ${JSON.stringify(registro.enlaces)}`);
const eml = readFileSync(path.join(BUZON, registro.archivo), "latin1");
exigir(eml.includes(`orden_compra_${numero}.pdf`), "El correo no trae el PDF de la OC");
paso("correo con el PDF, el Excel y el enlace del proveedor");

// 3. El proveedor, sin cuenta, abre el enlace: ve solo su pedido y confirma la fecha.
const enlaceLocal = enlace.replace(/^https?:\/\/[^/]+/, BASE);
await proveedor.goto(enlaceLocal);
await proveedor.getByRole("heading", { name: `Orden de compra N° ${numero}` }).waitFor({ timeout: 30000 });
const textoPagina = (await proveedor.locator("main").textContent()) ?? "";
exigir(!textoPagina.includes(correoProveedor) && !textoPagina.includes(ordenId) && !textoPagina.includes("$"), "La página muestra más que la OC");
await foto(proveedor, "01-pedido-proveedor");
const manana = new Date(Date.now() + 2 * 86400000).toLocaleDateString("sv-SE", { timeZone: "America/Santiago" });
await proveedor.fill("#fecha_entrega", manana);
await proveedor.getByRole("button", { name: "Confirmar fecha" }).click();
await esperarAviso(proveedor, "Le avisamos al cliente");
exigir((await proveedor.getByRole("button", { name: "Confirmar fecha" }).count()) === 0, "Se puede confirmar dos veces");
await foto(proveedor, "02-confirmada");
paso("el proveedor confirmó la fecha");

// 4. Marca «despachado»: ya no se puede repetir.
await proveedor.getByRole("button", { name: "Marcar como despachado" }).click();
await esperarAviso(proveedor, "va en camino");
exigir((await proveedor.getByRole("button", { name: "Marcar como despachado" }).count()) === 0, "Se puede despachar dos veces");
await foto(proveedor, "03-despachada");
paso("el proveedor marcó despachado");

// 5. El dueño ve la OC en camino y el aviso de Abastín por WhatsApp (simulado).
await dueno.goto(`${BASE}/ordenes/${ordenId}`);
await dueno.getByText(/En camino: .* la despachó/).first().waitFor({ timeout: 30000 });
await foto(dueno, "04-oc-en-camino");
await dueno.goto(`${BASE}/dev/whatsapp`);
await dueno.locator("li", { hasText: `OC N° ${numero}: va en camino` }).first().waitFor({ timeout: 30000 });
exigir((await dueno.locator("li", { hasText: `OC N° ${numero}` }).filter({ hasText: /confirmó la OC|propone entregar/ }).count()) > 0, "Falta el aviso de la confirmación");
await foto(dueno, "05-aviso-whatsapp");
await dueno.goto(`${BASE}/abastin`);
await dueno.getByRole("heading", { name: "Novedades de proveedores" }).waitFor({ timeout: 30000 });
paso("Abastín avisó al dueño al confirmar y al despachar; la OC muestra «en camino»");

// Deja el canal en la app y el plan de antes para los demás recorridos.
sql(`UPDATE abasto.empresa SET abastin_canal_aprobacion = 'app' WHERE id = '${empresaId}'`);
sql(`UPDATE abasto.plan_asignado SET plan_id = '${planAntes}' WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
exigir(errores.length === 0, `Errores en la página: ${errores.join(" | ")}`);
await navegador.close();
console.log("Recorrido completo.");
