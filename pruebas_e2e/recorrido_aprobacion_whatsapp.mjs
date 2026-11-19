// Recorrido de la aprobación por WhatsApp simulado (05 RF-ABA-146, decisión del fundador del 18-11-2026), con API, trabajador y
// web levantados (`infra/local/levantar_abasto.cmd`): el dueño elige WhatsApp → «Revisar ahora» → el mensaje llega a la bandeja
// /dev/whatsapp → responde «dale» → el trabajador manda la OC al proveedor y el correo queda en el buzón. El mismo enlace ya no sirve.
// Uso: CANAL=msedge BASE=http://localhost:3010 node pruebas_e2e/recorrido_aprobacion_whatsapp.mjs
// Preparación (no son funciones del producto): con `psql` se anulan las OC abiertas de corridas anteriores y se pone un correo de
// pedidos único a los proveedores de la empresa, para reconocer el correo en el buzón.
import { execFileSync } from "node:child_process";
import { mkdirSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3010";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "whatsapp");
const EMPRESA = process.env.EMPRESA ?? "Ferretería Los Aromos de Prueba";
const entorno = Object.fromEntries(
  readFileSync(".env", "utf-8")
    .split(/\r?\n/)
    .filter((l) => /^[A-Z0-9_]+=/.test(l))
    .map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1).replace(/^"|"$/g, "")]),
);
const BUZON = entorno.ABASTO_BUZON_DIR;
const correoProveedor = `pedidos.wa.${Date.now()}@abasto.test`;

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
const correosDelBuzon = () =>
  readdirSync(BUZON)
    .filter((f) => f.endsWith(".eml"))
    .map((f) => readFileSync(path.join(BUZON, f), "latin1"))
    .filter((t) => t.includes(correoProveedor));
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const paso = (t) => console.log(`ok: ${t}`);

mkdirSync(CAPTURAS, { recursive: true });
mkdirSync(BUZON, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const pagina = await (await navegador.newContext({ viewport: { width: 1360, height: 900 } })).newPage();
const errores = [];
pagina.on("pageerror", (e) => errores.push(String(e)));
const foto = (n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const esperarAviso = (t) => pagina.locator(".aviso.exito, .aviso.error, .aviso--exito, .aviso--error", { hasText: t }).first().waitFor({ timeout: 60000 });

const empresaId = sql(`SELECT id FROM abasto.empresa WHERE nombre_fantasia = ${literal(EMPRESA)}`);
exigir(empresaId, `No existe la empresa ${EMPRESA}`);
sql(`UPDATE abasto.orden_compra SET estado = 'anulada', motivo_rechazo = 'Limpieza del recorrido', aprobacion_token_hash = NULL, aprobacion_token_vence_en = NULL WHERE empresa_id = '${empresaId}' AND estado IN ('borrador', 'por_aprobar', 'aprobada', 'enviada', 'recepcion_parcial')`);
sql(`UPDATE abasto.proveedor SET correo_pedidos = ${literal(correoProveedor)} WHERE empresa_id = '${empresaId}'`);
// WhatsApp es de Premium y Corporativo (decisión del fundador del 18-11-2026): el recorrido corre en Premium y vuelve al plan de antes.
const planAntes = sql(`SELECT plan_id FROM abasto.plan_asignado WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
sql(`UPDATE abasto.plan_asignado SET plan_id = (SELECT id FROM app.plan_vigente('pago')) WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);

// 1. El dueño elige WhatsApp como canal de aprobación.
await pagina.goto(`${BASE}/entrar-local`);
await pagina.getByRole("button", { name: `Entrar a ${EMPRESA}` }).click();
await pagina.waitForLoadState("networkidle");
await pagina.goto(`${BASE}/abastin`);
await pagina.check('input[name="canal"][value="whatsapp"]');
await pagina.getByRole("button", { name: "Guardar", exact: true }).click();
await esperarAviso("cómo apruebas");
exigir(sql(`SELECT abastin_canal_aprobacion FROM abasto.empresa WHERE id = '${empresaId}'`) === "whatsapp", "El canal no quedó en WhatsApp");
await foto("01-canal-whatsapp");
paso("canal de aprobación: WhatsApp");

// 2. «Revisar ahora»: Abastin arma las propuestas y «manda» el WhatsApp; nada sale todavía al proveedor.
await pagina.getByRole("button", { name: "Revisar ahora" }).click();
await esperarAviso("Revisé tus datos");
exigir(correosDelBuzon().length === 0, "Salió un correo al proveedor antes de aprobar");
await pagina.goto(`${BASE}/dev/whatsapp`);
const mensaje = pagina.locator("li.tarjeta", { hasText: "Responde «dale»" }).first();
await mensaje.waitFor({ timeout: 30000 });
const textoMensaje = (await mensaje.textContent()) ?? "";
const numero = textoMensaje.match(/OC N° (\d+)/)?.[1];
exigir(numero, `No encuentro el número de OC en: ${textoMensaje}`);
const ordenId = sql(`SELECT id FROM abasto.orden_compra WHERE empresa_id = '${empresaId}' AND numero = ${numero}`);
const enlace = textoMensaje.match(/https?:\/\/\S+\/aprobar\/[\w-]+/)?.[0];
exigir(enlace, "El mensaje no trae el enlace de aprobación");
await foto("02-bandeja-whatsapp");
paso(`WhatsApp simulado con la OC N° ${numero}`);

// 3. «dale»: aprueba con el mismo control que el botón y el trabajador manda el correo al proveedor.
await mensaje.getByRole("button", { name: "Responder «dale»" }).click();
await esperarAviso(`OC N° ${numero}`);
const desde = Date.now();
while (sql(`SELECT estado FROM abasto.orden_compra WHERE id = '${ordenId}'`) !== "enviada") {
  exigir(Date.now() - desde < 90000, "El trabajador no envió la OC");
  await pagina.waitForTimeout(1000);
}
const [correoOc] = correosDelBuzon();
exigir(correoOc && correoOc.includes(`orden_compra_${numero}.pdf`), "No está el correo de la OC con su PDF en el buzón");
await foto("03-dale");
paso(`«dale» → OC N° ${numero} enviada; correo en el buzón para ${correoProveedor}`);

// 4. Un solo uso: el mismo enlace ya no sirve.
await pagina.goto(enlace.replace(/^https?:\/\/[^/]+/, BASE));
await pagina.getByText("ya no sirve").first().waitFor({ timeout: 30000 });
await foto("04-enlace-usado");
paso("el enlace usado ya no sirve");

// Deja el canal en la app para los demás recorridos.
sql(`UPDATE abasto.empresa SET abastin_canal_aprobacion = 'app' WHERE id = '${empresaId}'`);
sql(`UPDATE abasto.plan_asignado SET plan_id = '${planAntes}' WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
exigir(errores.length === 0, `Errores en la página: ${errores.join(" | ")}`);
await navegador.close();
console.log("Recorrido completo.");
