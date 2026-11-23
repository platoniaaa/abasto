// Recorrido de «Conectar mi WhatsApp» con un toque (B10, decisión del fundador del 20-11-2026), con API, trabajador y web
// levantados y WhatsApp simulado (nada sale a Meta): el dueño en Premium pide el enlace wa.me (con su QR) → lo «envía» desde la
// bandeja simulada /dev/whatsapp con un número → queda pendiente y la app pregunta «¿Este es tu número? +56 9 **** 0003»
// (revisión de seguridad del 21-11-2026) → «Sí, es mi número» lo verifica, le llega la bienvenida de Abastín y el correo
// «Se vinculó tu WhatsApp» → el mismo mensaje ya no sirve → ve su equipo en WhatsApp → «salir» lo desconecta → el
// recordatorio suave de Inicio se puede esconder → «No, no fui yo» descarta un número y avisa por correo → el panel del fundador cuenta las personas conectadas sin mostrar números.
// Uso: CANAL=msedge BASE=http://localhost:3050 node pruebas_e2e/recorrido_conectar_whatsapp.mjs
// Preparación (no son funciones del producto): con `psql` se pasa la empresa a Premium y se borran sus canales de corridas
// anteriores; al final vuelve al plan de antes.
import { execFileSync } from "node:child_process";
import { mkdirSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.BASE ?? "http://localhost:3050";
const CAPTURAS = process.env.CAPTURAS ?? path.join(".local", "capturas", "conectar-whatsapp");
const EMPRESA = process.env.EMPRESA ?? "Ferretería Los Aromos de Prueba";
const NUMERO = "+56 9 7000 0003";
const entorno = Object.fromEntries(
  readFileSync(".env", "utf-8")
    .split(/\r?\n/)
    .filter((l) => /^[A-Z0-9_]+=/.test(l))
    .map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1).replace(/^"|"$/g, "")]),
);
const BUZON = entorno.ABASTO_BUZON_DIR || ".buzon";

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
const asuntosDelBuzon = () => {
  mkdirSync(BUZON, { recursive: true });
  return readdirSync(BUZON)
    .filter((f) => f.endsWith(".json"))
    .map((f) => JSON.parse(readFileSync(path.join(BUZON, f), "utf-8")).asunto ?? "");
};

mkdirSync(CAPTURAS, { recursive: true });
const navegador = await chromium.launch(process.env.CANAL ? { channel: process.env.CANAL } : {});
const contexto = await navegador.newContext({ viewport: { width: 1360, height: 900 } });
const pagina = await contexto.newPage();
const errores = [];
pagina.on("pageerror", (e) => errores.push(String(e)));
const foto = (n) => pagina.screenshot({ path: path.join(CAPTURAS, `${n}.png`), fullPage: true });
const aviso = (t) => pagina.locator(".aviso.exito, .aviso.error, .aviso--exito, .aviso--error", { hasText: t }).first().waitFor({ timeout: 30000 });
const simular = async (texto) => {
  await pagina.goto(`${BASE}/dev/whatsapp?texto=${encodeURIComponent(texto)}`);
  await pagina.fill("#sim-numero", NUMERO);
  await pagina.getByRole("button", { name: "Enviar a Abastín" }).click();
  await aviso("Abastín recibió tu mensaje");
  return (await pagina.locator(".aviso").first().textContent()) ?? "";
};

const mascara = `+56 9 **** ${NUMERO.slice(-4)}`;
/** En Abastín: la pregunta «¿Este es tu número?» con el número enmascarado, y la respuesta. */
const responder = async (boton, esperado) => {
  await pagina.goto(`${BASE}/abastin#mis-canales`);
  const numero = pagina.locator("#cw-por-confirmar");
  await numero.waitFor({ timeout: 30000 });
  exigir((await numero.textContent()) === mascara, `Número enmascarado inesperado: ${await numero.textContent()}`);
  await pagina.getByRole("button", { name: boton }).click();
  await aviso(esperado);
};

const empresaId = sql(`SELECT id FROM abasto.empresa WHERE nombre_fantasia = ${literal(EMPRESA)}`);
exigir(empresaId, `No existe la empresa ${EMPRESA}`);
const planAntes = sql(`SELECT plan_id FROM abasto.plan_asignado WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
sql(`UPDATE abasto.plan_asignado SET plan_id = (SELECT id FROM app.plan_vigente('pago')) WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
sql(`DELETE FROM abasto.canal_persona WHERE empresa_id = '${empresaId}'`);
const verificados = () => sql(`SELECT count(*) FROM abasto.canal_persona WHERE empresa_id = '${empresaId}' AND canal = 'whatsapp' AND verificado_en IS NOT NULL`);

try {
  // 1. Recordatorio suave en Inicio para quien aprueba y no conectó WhatsApp; «Ahora no» lo esconde.
  await pagina.goto(`${BASE}/entrar-local`);
  await pagina.getByRole("button", { name: `Entrar a ${EMPRESA}` }).click();
  await pagina.waitForURL("**/inicio**");
  const recordatorio = pagina.getByRole("heading", { name: "Aprueba pedidos desde el celular" });
  await recordatorio.waitFor({ timeout: 30000 });
  await foto("01-recordatorio");
  await pagina.getByRole("button", { name: "Ahora no" }).click();
  await pagina.waitForLoadState("networkidle");
  await pagina.goto(`${BASE}/inicio`);
  exigir((await recordatorio.count()) === 0, "El recordatorio sigue después de «Ahora no»");
  paso("recordatorio suave en Inicio, y «Ahora no» lo esconde");

  // 2. «Conectar mi WhatsApp»: enlace wa.me con el código de un solo uso y su QR.
  await pagina.goto(`${BASE}/abastin#mis-canales`);
  await pagina.locator("#mis-canales").getByRole("button", { name: "Conectar mi WhatsApp" }).click();
  const textoEnlace = (await pagina.locator("#cw-texto").textContent({ timeout: 30000 })) ?? "";
  exigir(/^Conectar Abasto: AB-(?:[A-Z2-9]{5}-){3}[A-Z2-9]{5}$/.test(textoEnlace), `Mensaje inesperado: ${textoEnlace}`);
  const href = (await pagina.locator("#cw-abrir").getAttribute("href")) ?? "";
  exigir(href === `https://wa.me/56900000000?text=${encodeURIComponent(textoEnlace)}`, `Enlace inesperado: ${href}`);
  exigir((await pagina.locator("svg.qr path").getAttribute("d"))?.startsWith("M"), "No se dibujó el QR");
  await foto("02-enlace-y-qr");
  paso("enlace wa.me con el mensaje listo y su QR");

  // 3. La persona lo envía (bandeja simulada = webhook de Meta): queda pendiente hasta confirmarlo en la app.
  const asuntosAntes = asuntosDelBuzon().length;
  exigir((await simular(textoEnlace)).includes("Abastín recibió tu mensaje."), "El mensaje del enlace no se aplicó");
  exigir(verificados() === "0", "El número quedó verificado sin confirmar en la app");
  await pagina.locator("li.tarjeta", { hasText: "confirma que este es tu número" }).first().waitFor({ timeout: 30000 });
  await pagina.goto(`${BASE}/abastin#mis-canales`);
  await pagina.locator("#cw-por-confirmar").waitFor({ timeout: 30000 });
  await foto("03a-este-es-tu-numero");
  await responder("Sí, es mi número", "quedó conectado");
  exigir(verificados() === "1", "El número no quedó verificado");
  await pagina.goto(`${BASE}/dev/whatsapp`);
  exigir(sql(`SELECT destino FROM abasto.canal_persona WHERE empresa_id = '${empresaId}' AND canal = 'whatsapp'`) === NUMERO.replaceAll(" ", ""), "Quedó otro número");
  await pagina.locator("li.tarjeta", { hasText: "Para desconectar este WhatsApp, escribe «salir»" }).first().waitFor({ timeout: 30000 });
  await foto("03-bienvenida");
  let correoVinculo = false;
  for (const desde = Date.now(); !correoVinculo && Date.now() - desde < 30000; await pagina.waitForTimeout(500))
    correoVinculo = asuntosDelBuzon().slice(asuntosAntes).includes("Se vinculó tu WhatsApp a Abasto") || asuntosDelBuzon().includes("Se vinculó tu WhatsApp a Abasto");
  exigir(correoVinculo, "No llegó el correo «Se vinculó tu WhatsApp»");
  paso("número pendiente, «¿Este es tu número?» con el número enmascarado, «Sí» lo verifica, bienvenida y correo");

  // 4. El mismo mensaje ya no sirve (un solo uso).
  exigir((await simular(textoEnlace)).includes("no aplicó nada"), "El código se pudo usar dos veces");
  paso("el código del enlace es de un solo uso");

  // 5. En la app: verificado, el equipo y Configuración lo muestran.
  await pagina.goto(`${BASE}/abastin#mis-canales`);
  await pagina.locator("#whatsapp-verificado").waitFor({ timeout: 30000 });
  const equipo = pagina.locator("#equipo-whatsapp");
  await equipo.waitFor({ timeout: 30000 });
  exigir(((await equipo.textContent()) ?? "").includes("Conectado"), "El equipo no muestra el WhatsApp conectado");
  exigir(!((await equipo.textContent()) ?? "").includes("7000"), "El equipo muestra el número");
  await foto("04-verificado-y-equipo");
  await pagina.goto(`${BASE}/configuracion`);
  await pagina.getByText("Tu WhatsApp está conectado").first().waitFor({ timeout: 30000 });
  paso("Abastín, el equipo y Configuración muestran el WhatsApp conectado (sin el número)");

  // 6. «salir» desde el número lo desconecta.
  await simular("salir");
  exigir(verificados() === "0", "«salir» no desconectó el número");
  await pagina.locator("li.tarjeta", { hasText: "desconecté este WhatsApp" }).first().waitFor({ timeout: 30000 });
  exigir(sql(`SELECT count(*) FROM abasto.auditoria WHERE empresa_id = '${empresaId}' AND accion = 'canal_persona.quitado' AND antes->>'via' = 'salir'`) !== "0", "«salir» no quedó en la auditoría");
  await foto("05-salir");
  paso("«salir» desconecta el WhatsApp y queda en la auditoría");

  // 7. «No, no fui yo»: el número no queda, el código deja de servir, queda en la auditoría y llega un correo.
  const pedirEnlace = async () => {
    await pagina.goto(`${BASE}/abastin#mis-canales`);
    await pagina.locator("#mis-canales").getByRole("button", { name: "Conectar mi WhatsApp" }).click();
    return (await pagina.locator("#cw-texto").textContent({ timeout: 30000 })) ?? "";
  };
  const textoRechazado = await pedirEnlace();
  await simular(textoRechazado);
  await responder("No, no fui yo", "no conecté ese número");
  exigir(verificados() === "0", "«No, no fui yo» dejó el número conectado");
  exigir(sql(`SELECT count(*) FROM abasto.auditoria WHERE empresa_id = '${empresaId}' AND accion = 'canal_persona.rechazado'`) !== "0", "El rechazo no quedó en la auditoría");
  exigir((await simular(textoRechazado)).includes("no aplicó nada"), "El código rechazado se pudo volver a usar");
  let correoRechazo = false;
  for (const desde = Date.now(); !correoRechazo && Date.now() - desde < 30000; await pagina.waitForTimeout(500))
    correoRechazo = asuntosDelBuzon().some((a) => a.startsWith("Rechazaste un WhatsApp"));
  exigir(correoRechazo, "No llegó el correo del rechazo");
  await foto("05b-no-fui-yo");
  paso("«No, no fui yo» descarta el número y el código, queda en la auditoría y avisa por correo");

  // 8. Panel del fundador: estado del canal y personas conectadas por empresa, sin números.
  await simular(await pedirEnlace());
  await responder("Sí, es mi número", "quedó conectado");
  exigir(verificados() === "1", "No se volvió a conectar");
  await contexto.clearCookies();
  await pagina.goto(`${BASE}/entrar-local`);
  await pagina.getByRole("button", { name: "Entrar a Panel del fundador" }).click();
  await pagina.waitForURL("**/plataforma**");
  await pagina.goto(`${BASE}/plataforma/whatsapp`);
  await pagina.getByRole("heading", { name: "WhatsApp de Abastín" }).waitFor({ timeout: 30000 });
  const fila = pagina.locator("tr", { hasText: EMPRESA });
  exigir(((await fila.textContent()) ?? "").trim().endsWith("1"), `La empresa no cuenta 1 persona conectada: ${await fila.textContent()}`);
  exigir(!((await pagina.textContent("main")) ?? "").includes("70000003"), "El panel muestra un número de cliente");
  await pagina.getByRole("button", { name: "Marcar aprobada abastin_aprobacion_oc" }).click();
  await aviso("como aprobada");
  await pagina.getByRole("button", { name: "Desmarcar abastin_aprobacion_oc" }).click();
  await aviso("Desmarqué");
  await foto("06-panel-fundador");
  paso("panel del fundador: estado del canal, plantillas marcadas y personas conectadas por empresa");
} finally {
  sql(`DELETE FROM abasto.canal_persona WHERE empresa_id = '${empresaId}'`);
  sql(`UPDATE abasto.plan_asignado SET plan_id = '${planAntes}' WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
}
exigir(errores.length === 0, `Errores en la página: ${errores.join(" | ")}`);
await navegador.close();
console.log("Recorrido completo.");
