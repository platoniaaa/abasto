// Recorrido de la aprobación por WhatsApp simulado (05 RF-ABA-146, decisión del fundador del 18-11-2026), con API, trabajador y
// web levantados (`infra/local/levantar_abasto.cmd`): el dueño elige WhatsApp → «Revisar ahora» → el mensaje llega a la bandeja
// /dev/whatsapp → responde «dale» → el trabajador manda la OC al proveedor y el correo queda en el buzón. El mismo enlace ya no sirve.
// Uso: CANAL=msedge BASE=http://localhost:3010 node pruebas_e2e/recorrido_aprobacion_whatsapp.mjs
// B10 (paso 5): con la API arrancada con WHATSAPP_SECRETO_APP (infra/local/levantar_3090.ps1 -SegundaClave no pone uno sintético),
// verifica el número del dueño y aprueba con el botón del webhook firmado; `API` es la URL de la API (por defecto, BASE con 8090).
// Preparación (no son funciones del producto): con `psql` se anulan las OC abiertas de corridas anteriores y se pone un correo de
// pedidos único a los proveedores de la empresa, para reconocer el correo en el buzón.
import { execFileSync } from "node:child_process";
import { createHmac } from "node:crypto";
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

// 5. B10: el dueño verifica su número con el código que le llega por WhatsApp (bandeja simulada) y el aviso siguiente sale a ese
// número con los botones «Dale»/«No». El webhook firmado (simulado aquí con el secreto local) aprueba con el botón una sola vez.
const NUMERO = "+56 9 7000 0001";
// La API de cada ensayo va en 80x0 junto a su web en 30x0 (3030 → 8030, 3090 → 8090).
const API = process.env.API ?? BASE.replace(/:30(\d)0$/, (_, n) => `:80${n}0`);
const SECRETO = process.env.WHATSAPP_SECRETO_APP ?? "secreto-local-de-prueba-whatsapp";
const CARPETA_WA = entorno.ABASTO_WHATSAPP_DIR || ".whatsapp";
const mensajesWa = () =>
  readdirSync(CARPETA_WA)
    .filter((f) => f.endsWith(".json"))
    .sort()
    .map((f) => JSON.parse(readFileSync(path.join(CARPETA_WA, f), "utf-8")))
    .filter((m) => m.empresa_id === empresaId);
sql(`DELETE FROM abasto.canal_persona WHERE empresa_id = '${empresaId}'`);
await pagina.goto(`${BASE}/abastin`);
await pagina.fill("#mc-numero", NUMERO);
await pagina.getByRole("button", { name: "Mandarme el código" }).click();
await pagina.getByText("Te mandé el código").first().waitFor({ timeout: 30000 });
const conCodigo = mensajesWa().filter((m) => m.texto.includes("Tu código de Abasto")).at(-1);
const codigo = conCodigo?.texto.match(/\b(\d{6})\b/)?.[1];
exigir(codigo && conCodigo.destino === NUMERO.replaceAll(" ", ""), "No llegó el código de verificación a la bandeja simulada");
await pagina.fill("#mc-confirmar", codigo);
await pagina.getByRole("button", { name: "Verificar mi número" }).click();
await pagina.getByText("quedó verificado").first().waitFor({ timeout: 30000 });
exigir(
  sql(`SELECT count(*) FROM abasto.canal_persona WHERE empresa_id = '${empresaId}' AND verificado_en IS NOT NULL`) === "1",
  "El número no quedó verificado",
);
await foto("05-whatsapp-verificado");
paso("número de WhatsApp verificado con el código que llegó por el canal");

sql(`UPDATE abasto.orden_compra SET estado = 'anulada', motivo_rechazo = 'Limpieza del recorrido', aprobacion_token_hash = NULL, aprobacion_token_vence_en = NULL WHERE empresa_id = '${empresaId}' AND estado IN ('borrador', 'por_aprobar')`);
sql(`UPDATE abasto.empresa SET abastin_canal_aprobacion = 'whatsapp' WHERE id = '${empresaId}'`);
const antesDeRevisar = mensajesWa().length;
await pagina.getByRole("button", { name: "Revisar ahora" }).click();
await esperarAviso("Revisé tus datos");
const aviso = mensajesWa()
  .slice(antesDeRevisar)
  .find((m) => m.referencia && m.texto.includes("Responde «dale»"));
exigir(aviso && aviso.destino === NUMERO.replaceAll(" ", ""), "El aviso no salió al número verificado con su referencia");
const enviadosAntes = correosDelBuzon().length;
const cuerpo = JSON.stringify({
  entry: [
    {
      changes: [
        {
          value: {
            messages: [{ from: "56970000001", id: `wamid.recorrido.${Date.now()}`, type: "button", button: { text: "Dale", payload: `dale:${aviso.referencia}` } }],
          },
        },
      ],
    },
  ],
});
const firma = "sha256=" + createHmac("sha256", SECRETO).update(cuerpo).digest("hex");
const webhook = async () => {
  const r = await fetch(`${API}/api/v1/canales/whatsapp/webhook`, {
    method: "POST",
    body: cuerpo,
    headers: { "Content-Type": "application/json", "X-Hub-Signature-256": firma },
  });
  return { estado: r.status, datos: await r.json() };
};
const primera = await webhook();
exigir(primera.estado === 200 && primera.datos.aplicados === 1, `El webhook no aplicó el «dale»: ${JSON.stringify(primera)}`);
const desdeWebhook = Date.now();
while (sql(`SELECT estado FROM abasto.orden_compra WHERE id = '${aviso.orden_id}'`) !== "enviada") {
  exigir(Date.now() - desdeWebhook < 90000, "El trabajador no envió la OC aprobada por el webhook");
  await pagina.waitForTimeout(1000);
}
const reenviada = await webhook();
exigir(reenviada.estado === 200 && reenviada.datos.aplicados === 0, `El reenvío volvió a aprobar: ${JSON.stringify(reenviada)}`);
await pagina.waitForTimeout(3000);
exigir(correosDelBuzon().length === enviadosAntes + 1, "El proveedor no recibió exactamente un correo por la OC aprobada por WhatsApp");
paso("botón «Dale» del webhook firmado → OC enviada; el mismo mensaje reenviado no aprueba dos veces");
sql(`DELETE FROM abasto.canal_persona WHERE empresa_id = '${empresaId}'`);

// Deja el canal en la app para los demás recorridos.
sql(`UPDATE abasto.empresa SET abastin_canal_aprobacion = 'app' WHERE id = '${empresaId}'`);
sql(`UPDATE abasto.plan_asignado SET plan_id = '${planAntes}' WHERE empresa_id = '${empresaId}' AND hasta IS NULL`);
exigir(errores.length === 0, `Errores en la página: ${errores.join(" | ")}`);
await navegador.close();
console.log("Recorrido completo.");
