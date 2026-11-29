import { mkdtemp, readdir, readFile, writeFile } from "node:fs/promises";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "vitest";

import plantillas from "./correo.plantillas.generado.json";
import { destinatarioPermitido, enviarCorreoDeCuenta, ErrorEnvioCorreo, leerConfiguracionCorreo, renderizarPlantilla } from "./correo";

const CASOS = JSON.parse(readFileSync(new URL("../../../api/pruebas/datos/correo_casos.json", import.meta.url), "utf8")) as Array<{
  nombre: string; plantilla: string; datos: Record<string, string>; esperado: { asunto: string; texto: string; html: string };
}>;
const ENLACE = "http://localhost:3000/api/auth/verify-email?token=T1";
const VERIFICACION = { plantilla: "verificacion", destinatario: "ana@abasto.test", datos: { nombre: "Ana", enlace: ENLACE, vigencia: "24 horas" } } as const;

test("RF-ARQ-010.CA6 · la web entrega solo a la lista permitida", async () => {
  for (const ambiente of ["local", "ci", "pruebas"] as const) {
    expect(["ana@abasto.test", "ANA@Abasto.Test"].every((c) => destinatarioPermitido(c, ambiente))).toBe(true);
    expect(["ana@gmail.com", "ana@evil.abasto.test", "ana@abasto.test.cl"].some((c) => destinatarioPermitido(c, ambiente))).toBe(false);
  }
  expect(destinatarioPermitido("ana@gmail.com", "produccion")).toBe(true);
  const carpeta = await mkdtemp(join(tmpdir(), "buzon-"));
  const config = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "pruebas", ABASTO_BUZON_DIR: carpeta, CORREO_CLAVE_WEB: "x" });
  expect(await enviarCorreoDeCuenta({ ...VERIFICACION, destinatario: "ana@gmail.com" }, config)).toEqual({ estado: "suprimido_en_pruebas", proveedorMensajeId: null });
  expect(await readdir(carpeta)).toEqual([]);
});

test("RF-PLAT-114.CA1 · la verificación del correo se escribe en el buzón con el formato de la API", async () => {
  const carpeta = await mkdtemp(join(tmpdir(), "buzon-"));
  const config = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "local", ABASTO_BUZON_DIR: carpeta });
  const resultado = await enviarCorreoDeCuenta(VERIFICACION, config);
  const archivos = await readdir(carpeta);
  const [json] = archivos.filter((n) => n.endsWith(".json"));
  const registro = JSON.parse(await readFile(join(carpeta, json), "utf8"));
  expect(archivos).toHaveLength(2);
  expect(Object.keys(registro)).toEqual(["v", "id", "creado_en", "pieza", "tipo", "destinatario", "remitente", "asunto", "enlaces", "referencia", "archivo"]);
  expect(registro).toMatchObject({
    v: 1, pieza: "web", tipo: "verificacion", destinatario: "ana@abasto.test", asunto: "Confirma tu correo y te mostramos qué comprar esta semana", enlaces: [ENLACE],
    referencia: { entidad: null, entidad_id: null, empresa_id: null }, archivo: json.replace(/\.json$/, ".eml"),
  });
  expect(resultado).toEqual({ estado: "enviado", proveedorMensajeId: `buzon-${registro.id}` });
  const eml = await readFile(join(carpeta, registro.archivo), "utf8");
  expect(eml).toMatch(/^To: ana@abasto\.test\r?$/m);
  // El asunto lleva tildes: sale en palabras codificadas (RFC 2047) que, juntas, dicen lo mismo.
  const asunto = /^Subject: (.+(?:\r?\n[ \t].+)*)/m.exec(eml)![1];
  const decodificado = [...asunto.matchAll(/=\?UTF-8\?B\?([A-Za-z0-9+/=]+)\?=/gi)].map((m) => Buffer.from(m[1], "base64").toString("utf8")).join("");
  expect(decodificado).toBe("Confirma tu correo y te mostramos qué comprar esta semana");
  const cuerpos = [...eml.matchAll(/Content-Transfer-Encoding: base64\r?\n\r?\n([A-Za-z0-9+/=\r\n]+)/g)].map((m) => Buffer.from(m[1].replace(/\s/g, ""), "base64").toString("utf8"));
  expect(cuerpos).toHaveLength(2);
  expect(cuerpos.every((c) => c.includes(ENLACE))).toBe(true);
});

test("RF-PLAT-114.CA2 · las plantillas de cuenta salen en español con tuteo", () => {
  const cuenta = ["verificacion", "recuperacion", "ya_tienes_cuenta", "contrasena_cambiada", "bloqueo_por_intentos"];
  expect(cuenta.every((c) => c in plantillas)).toBe(true);
  for (const codigo of cuenta) {
    const datos = Object.fromEntries((plantillas as unknown as Record<string, { campos: string[] }>)[codigo].campos.map((c) => [c, `valor-${c}`]));
    const { asunto, texto } = renderizarPlantilla(codigo, datos);
    expect(asunto.length).toBeGreaterThan(0);
    expect(Object.values(datos).every((v) => texto.includes(v))).toBe(true);
    expect(texto).not.toMatch(/\b(usted|ustedes)\b/i);
  }
  expect(renderizarPlantilla("verificacion", { nombre: "Ana", enlace: ENLACE, vigencia: "24 horas" }).asunto).toBe("Confirma tu correo y te mostramos qué comprar esta semana");
});

test("RF-ARQ-001.CA5 · la web lee solo su clave de correo y no tiene las de Claude ni las del almacenamiento", () => {
  const entorno = { ABASTO_AMBIENTE: "pruebas", CORREO_CLAVE_WEB: "clave-web", CORREO_CLAVE_TRABAJADOR: "otra", ANTHROPIC_API_KEY: "x", SUPABASE_SERVICE_ROLE_KEY: "y", ABASTO_BUZON_DIR: "/tmp/b" };
  const config = leerConfiguracionCorreo(entorno);
  expect(config.claveProveedor).toBe("clave-web");
  expect(Object.keys(config).sort()).toEqual(["ambiente", "carpetaBuzon", "claveProveedor", "proveedor", "remitente", "responderA"]);
  expect(JSON.stringify(config)).not.toMatch(/otra|ANTHROPIC|SUPABASE/);
  expect(() => leerConfiguracionCorreo({ ABASTO_AMBIENTE: "pruebas" })).toThrow("CORREO_CLAVE_WEB");
  const fuentes = (carpeta: string): string[] =>
    readdirSync(carpeta).flatMap((n) => (statSync(join(carpeta, n)).isDirectory() ? fuentes(join(carpeta, n)) : /\.(ts|tsx)$/.test(n) && !/\.test(-d)?\.tsx?$/.test(n) ? [join(carpeta, n)] : []));
  for (const ruta of fuentes(fileURLToPath(new URL("..", import.meta.url)))) {
    expect(readFileSync(ruta, "utf8"), ruta).not.toMatch(/ANTHROPIC|SUPABASE_SERVICE|STORAGE_|CORREO_CLAVE_TRABAJADOR/);
  }
});

test("RF-PLAT-114.CA2 · los casos dorados dan lo mismo que en Python", () => {
  expect(CASOS.length).toBeGreaterThanOrEqual(4);
  for (const caso of CASOS) expect(renderizarPlantilla(caso.plantilla, caso.datos), caso.nombre).toEqual(caso.esperado);
});

test("RF-PLAT-114.CA3 · si el buzón no se puede escribir, el error no lleva dirección ni enlace", async () => {
  const ocupado = join(await mkdtemp(join(tmpdir(), "buzon-")), "ocupado");
  await writeFile(ocupado, "x"); // una carpeta que en realidad es un archivo
  const config = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "local", ABASTO_BUZON_DIR: ocupado });
  const error = await enviarCorreoDeCuenta(VERIFICACION, config).catch((e: unknown) => e);
  expect(error).toBeInstanceOf(ErrorEnvioCorreo);
  expect((error as ErrorEnvioCorreo).codigo).toBe("BUZON_NO_ESCRIBIBLE");
  expect((error as ErrorEnvioCorreo).message).not.toMatch(/@|http|token/i);
});

test("los destinatarios con saltos de línea o varias direcciones se rechazan", async () => {
  const carpeta = await mkdtemp(join(tmpdir(), "buzon-"));
  const config = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "local", ABASTO_BUZON_DIR: carpeta });
  for (const malo of ["ana@abasto.test\r\nBcc: x@abasto.test", "a@abasto.test, b@abasto.test", "Ana <ana@abasto.test>", ""]) {
    const error = await enviarCorreoDeCuenta({ ...VERIFICACION, destinatario: malo }, config).catch((e: unknown) => e);
    expect((error as ErrorEnvioCorreo).codigo).toBe("DESTINATARIO_INVALIDO");
  }
  expect(await readdir(carpeta)).toEqual([]);
});

test("RF-ARQ-010.CA2 · con ABASTO_CORREO_PROVEEDOR=resend la web llama a Resend (simulado) y sus errores no llevan datos", async () => {
  const vistas: Array<{ url: string; init: RequestInit }> = [];
  const simulado = (estado: number) =>
    (async (url: string | URL | Request, init?: RequestInit) => {
      vistas.push({ url: String(url), init: init ?? {} });
      return Response.json(estado < 400 ? { id: "re-1" } : { message: "ana@gmail.com" }, { status: estado });
    }) as typeof fetch;
  const base = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "produccion", CORREO_CLAVE_WEB: "re_simulada", ABASTO_CORREO_PROVEEDOR: "resend" });
  const resultado = await enviarCorreoDeCuenta({ ...VERIFICACION, destinatario: "ana@gmail.com" }, { ...base, fetch: simulado(200) });
  expect(resultado).toEqual({ estado: "enviado", proveedorMensajeId: "re-1" });
  expect(vistas[0].url).toBe("https://api.resend.com/emails");
  expect((vistas[0].init.headers as Record<string, string>).Authorization).toBe("Bearer re_simulada");
  expect(JSON.parse(String(vistas[0].init.body)).to).toEqual(["ana@gmail.com"]);
  expect(JSON.parse(String(vistas[0].init.body)).reply_to).toBe("soporte@abastoapp.cl");
  const error = await enviarCorreoDeCuenta(VERIFICACION, { ...base, fetch: simulado(422) }).catch((e: unknown) => e);
  expect((error as ErrorEnvioCorreo).codigo).toBe("RESEND_422");
  const sinProveedor = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "produccion", CORREO_CLAVE_WEB: "x" });
  const error2 = await enviarCorreoDeCuenta(VERIFICACION, sinProveedor).catch((e: unknown) => e);
  expect((error2 as ErrorEnvioCorreo).codigo).toBe("PROVEEDOR_NO_DISPONIBLE");
});

test("los correos de cuenta llevan Reply-To de ABASTO_CORREO_RESPONDER_A (por defecto soporte@abastoapp.cl)", async () => {
  expect(leerConfiguracionCorreo({ ABASTO_AMBIENTE: "local" }).responderA).toBe("soporte@abastoapp.cl");
  const carpeta = await mkdtemp(join(tmpdir(), "buzon-"));
  const config = leerConfiguracionCorreo({ ABASTO_AMBIENTE: "local", ABASTO_BUZON_DIR: carpeta, ABASTO_CORREO_RESPONDER_A: "ayuda@abastoapp.cl" });
  await enviarCorreoDeCuenta(VERIFICACION, config);
  const eml = (await readdir(carpeta)).find((n) => n.endsWith(".eml"));
  expect(readFileSync(join(carpeta, String(eml)), "utf8")).toMatch(/\r\nReply-To: ayuda@abastoapp\.cl\r\n/);
});
