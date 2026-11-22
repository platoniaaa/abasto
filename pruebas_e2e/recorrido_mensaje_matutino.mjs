// Recorrido del mensaje matutino de Abastín (decisión del fundador del 18-11-2026), con API, trabajador y web levantados
// (`infra/local/levantar_abasto.cmd`):
// 1. En la app (plan sin canales): la configuración ofrece solo «app»; tras la revisión, Inicio muestra «Tu mensaje de Abastín
//    de hoy» con los números del motor y «Revisar y aprobar» lleva a /abastin.
// 2. Por WhatsApp simulado (Premium): el dueño elige WhatsApp y la hora actual; a su hora el trabajador revisa y el resumen llega a
//    /dev/whatsapp con «Revisar y aprobar». Nada sale al proveedor.
// Uso: CANAL=msedge BASE=http://localhost:3010 node pruebas_e2e/recorrido_mensaje_matutino.mjs
// Preparación (no son funciones del producto): con `psql` se anulan las OC abiertas, se cambia el plan de la empresa y se deja
// pendiente la revisión de hoy; al final se vuelve al plan y al canal de antes. No llama a la API de Claude.
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3010";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "matutino");
const EMPRESA = process.env.EMPRESA ?? "Ferretería Los Aromos de Prueba";
const ESPERA_TRABAJADOR_MS = Number(process.env.ESPERA_MS ?? 12 * 60 * 1000); // la revisión diaria pasa cada 10 minutos
const entorno = Object.fromEntries(
  readFileSync(".env", "utf-8")
    .split(/\r?\n/)
    .filter((l) => /^[A-Z0-9_]+=/.test(l))
    .map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1).replace(/^"|"$/g, "")]),
);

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
const exigir = (c, m) => {
  if (!c) throw new Error(m);
};
const paso = (t) => console.log(`ok: ${t}`);

const empresaId = sql(`SELECT id FROM abasto.empresa WHERE nombre_fantasia = ${literal(EMPRESA)}`);
exigir(empresaId, `No existe la empresa ${EMPRESA}`);
const planAntes = sql(`SELECT plan_id FROM abasto.plan_asignado WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
const canalAntes = sql(`SELECT abastin_canal_aprobacion FROM abasto.empresa WHERE id = '${empresaId}'`);
const ponerPlan = (codigo) =>
  sql(`UPDATE abasto.plan_asignado SET plan_id = (SELECT id FROM app.plan_vigente('${codigo}')) WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
// También las enviadas de otros recorridos: lo que va en camino cubre la necesidad y la revisión no propondría nada.
const limpiarOc = () =>
  sql(
    `UPDATE abasto.orden_compra SET estado = 'anulada', motivo_rechazo = 'Limpieza del recorrido', aprobacion_token_hash = NULL, aprobacion_token_vence_en = NULL WHERE empresa_id = '${empresaId}' AND estado IN ('borrador', 'por_aprobar', 'aprobada', 'enviada', 'recepcion_parcial')`,
  );
const enviadas = () => Number(sql(`SELECT count(*) FROM abasto.orden_compra WHERE empresa_id = '${empresaId}' AND estado = 'enviada'`));

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const pagina = await (await navegador.newContext({ viewport: { width: 1360, height: 900 } })).newPage();
const errores = [];
pagina.on("pageerror", (e) => errores.push(String(e)));
const foto = (n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const esperarAviso = (t) =>
  pagina.locator(".aviso.exito, .aviso.error, .aviso--exito, .aviso--error", { hasText: t }).first().waitFor({ timeout: 60000 });

try {
  limpiarOc();
  ponerPlan("gratis");
  sql(`UPDATE abasto.empresa SET abastin_canal_aprobacion = 'app' WHERE id = '${empresaId}'`);
  const enviadasAntes = enviadas();

  await pagina.goto(`${BASE}/entrar-local`);
  await pagina.getByRole("button", { name: `Entrar a ${EMPRESA}` }).click();
  await pagina.waitForLoadState("networkidle");

  // 1. En la app: solo «app» en la configuración; tarjeta en Inicio después de revisar.
  await pagina.goto(`${BASE}/abastin`);
  exigir((await pagina.locator('input[name="canal"]').count()) === 1, "Un plan sin canales no debería ofrecer más que la app");
  await pagina.getByText("Correo, WhatsApp y Teams vienen con Premium y Corporativo").first().waitFor();
  await pagina.getByRole("button", { name: "Revisar ahora" }).first().click();
  await esperarAviso("Revisé tus datos");
  await pagina.goto(`${BASE}/inicio`);
  const tarjeta = pagina.locator("section", { has: pagina.getByRole("heading", { name: "Tu mensaje de Abastín de hoy" }) });
  await tarjeta.waitFor({ timeout: 30000 });
  const textoTarjeta = (await tarjeta.textContent()) ?? "";
  exigir(/Hoy conviene pedir (1 orden|\d+ órdenes)/.test(textoTarjeta) && textoTarjeta.includes("$"), `La tarjeta no trae el resumen: ${textoTarjeta}`);
  exigir(textoTarjeta.includes("Nada se envía sin tu «dale»"), "La tarjeta no dice que nada se envía sin aprobación");
  await foto("01-tarjeta-inicio");
  await tarjeta.getByRole("link", { name: "Revisar y aprobar" }).click();
  await pagina.waitForURL(/\/abastin$/);
  paso("tarjeta matutina en Inicio con números del motor → /abastin");

  // 2. Por WhatsApp simulado en Premium, a la hora de revisión.
  limpiarOc();
  ponerPlan("pago");
  await pagina.goto(`${BASE}/abastin`);
  exigir((await pagina.locator('input[name="canal"]').count()) === 4, "Premium debería ofrecer app, correo, WhatsApp y Teams");
  await pagina.check('input[name="canal"][value="whatsapp"]');
  const horaSantiago = Number(
    new Intl.DateTimeFormat("es-CL", { timeZone: "America/Santiago", hour: "numeric", hourCycle: "h23" }).format(new Date()),
  );
  await pagina.selectOption("#hora-revision", String(horaSantiago));
  for (const d of await pagina.locator('input[name="dias"]').all()) await d.check();
  await pagina.getByRole("button", { name: "Guardar", exact: true }).click();
  await esperarAviso("cómo apruebas");
  exigir(sql(`SELECT abastin_canal_aprobacion FROM abasto.empresa WHERE id = '${empresaId}'`) === "whatsapp", "El canal no quedó en WhatsApp");
  sql(`UPDATE abasto.empresa SET abastin_revision_ultima_en = NULL WHERE id = '${empresaId}'`);
  await foto("02-canal-whatsapp");
  paso(`canal WhatsApp y revisión a las ${horaSantiago}:00`);

  const desde = Date.now();
  let mensaje;
  for (;;) {
    await pagina.goto(`${BASE}/dev/whatsapp`);
    mensaje = pagina.locator("li.tarjeta", { hasText: "Buenos días" }).filter({ hasText: "Hoy conviene pedir" }).first();
    const revisada = sql(`SELECT abastin_revision_ultima_en IS NOT NULL FROM abasto.empresa WHERE id = '${empresaId}'`) === "t";
    if (revisada && (await mensaje.count()) > 0) break;
    exigir(Date.now() - desde < ESPERA_TRABAJADOR_MS, "El trabajador no mandó el mensaje matutino");
    await pagina.waitForTimeout(15000);
  }
  const textoMensaje = (await mensaje.textContent()) ?? "";
  exigir(textoMensaje.includes("WhatsApp") && textoMensaje.includes("Nada se envía sin tu «dale»"), `Mensaje inesperado: ${textoMensaje}`);
  exigir((await mensaje.getByRole("button", { name: "Responder «dale»" }).count()) === 0, "El resumen no debe aprobar con «dale»");
  await foto("03-whatsapp-matutino");
  await mensaje.getByRole("link", { name: "Revisar y aprobar" }).click();
  await pagina.waitForURL(/\/abastin$/);
  exigir(enviadas() === enviadasAntes, "Salió una OC al proveedor sin aprobación");
  paso(`mensaje matutino por WhatsApp en ${Math.round((Date.now() - desde) / 1000)} s → /abastin; nada enviado`);
} finally {
  limpiarOc();
  sql(`UPDATE abasto.plan_asignado SET plan_id = '${planAntes}' WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
  sql(`UPDATE abasto.empresa SET abastin_canal_aprobacion = ${literal(canalAntes)} WHERE id = '${empresaId}'`);
  await navegador.close();
}
exigir(errores.length === 0, `Errores en la página: ${errores.join(" | ")}`);
console.log("Recorrido completo.");
