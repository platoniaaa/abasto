// Utilidades de las pruebas de Better Auth (solo pruebas; el análisis estático de la Tarea 14b las deja fuera del código de producción).
// Cada instancia usa la base desechable de la corrida (`inject("bdWebUrl")`, decisión 14.16) y su propio buzón de archivos.
import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { mkdtemp, readdir, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import type { Pool } from "pg";
import { inject } from "vitest";

import type { ConfiguracionAuth } from "../configuracion_auth";
import { crearBuzonArchivos } from "../correo_auth";
import { crearManejador } from "../manejador";
import { type AuthAbasto, crearAuth, crearPoolAuth } from "../servidor";

export const URL_WEB_DE_PRUEBA = "http://localhost:3000";
const RAIZ_REPO = fileURLToPath(new URL("../../../../../../", import.meta.url));
const PLAZO_DEL_BUZON_MS = 5_000;
const ESPERA_DEL_BUZON_MS = 50;
const SECRETO_DE_PRUEBA = "marca-de-posicion-de-prueba-0123456789abcdef"; // gitleaks:allow (valor sintético de prueba)

/** La configuración de las pruebas. Sin base, `bdWebUrl` apunta a un puerto cerrado: el pool nunca se conecta. */
export function configDePrueba(cambios: Partial<ConfiguracionAuth> = {}): ConfiguracionAuth {
  return {
    ambiente: "local",
    urlWeb: URL_WEB_DE_PRUEBA,
    secreto: SECRETO_DE_PRUEBA,
    bdWebUrl: "postgresql://nadie@127.0.0.1:1/nada",
    urlApi: "http://127.0.0.1:8000",
    google: null,
    microsoft: null,
    oauthSimulado: false,
    ...cambios,
  };
}

export type Instancia = {
  auth: AuthAbasto;
  manejar: (peticion: Request) => Promise<Response>;
  pool: Pool;
  buzon: string;
  config: ConfiguracionAuth;
};

export async function instanciaDePrueba(cambios: Partial<ConfiguracionAuth> = {}): Promise<Instancia> {
  const config = configDePrueba({ bdWebUrl: inject("bdWebUrl"), ...cambios });
  const pool = crearPoolAuth(config);
  const buzon = await mkdtemp(join(tmpdir(), "abasto-buzon-t14-"));
  const dependencias = { pool, correo: crearBuzonArchivos(buzon) };
  const auth = crearAuth(config, dependencias);
  const manejar = crearManejador(auth, config, dependencias);
  return { auth, manejar, pool, buzon, config };
}

export function correoDePrueba(etiqueta: string): string {
  return `t14-${etiqueta}-${randomBytes(4).toString("hex")}@abasto.test`;
}

// Cada archivo de prueba empieza en un punto al azar de 65.536 direcciones: así dos archivos seguidos no comparten el límite de 5
// ingresos por minuto de una misma IP (con 253 direcciones, las ~60 llamadas de un archivo chocaban con el siguiente).
const DIRECCIONES_DE_PRUEBA = 65_536;
let ultimaIp = Math.floor(Math.random() * DIRECCIONES_DE_PRUEBA);
/** Una IP del rango de pruebas de red (`198.18.0.0/15`, RFC 2544) distinta por llamada. */
export function ipDePrueba(): string {
  ultimaIp = (ultimaIp + 1) % DIRECCIONES_DE_PRUEBA;
  return `198.18.${Math.floor(ultimaIp / 256)}.${ultimaIp % 256}`;
}

type OpcionesPedir = { metodo?: string; cuerpo?: unknown; cookie?: string; origen?: string | null; ip?: string };

/** Arma la petición a `/api/auth<ruta>` (o a la ruta completa si ya empieza con `/api/auth/`) y la pasa por el manejador. */
export async function pedir(inst: Instancia, ruta: string, opciones: OpcionesPedir = {}): Promise<Response> {
  const metodo = opciones.metodo ?? "GET";
  const cabeceras = new Headers();
  const origen = opciones.origen === undefined ? inst.config.urlWeb : opciones.origen;
  if (origen !== null) cabeceras.set("Origin", origen);
  if (opciones.cookie) cabeceras.set("Cookie", opciones.cookie);
  if (opciones.ip) cabeceras.set("x-forwarded-for", opciones.ip);
  const init: RequestInit = { method: metodo, headers: cabeceras };
  if (opciones.cuerpo !== undefined && metodo !== "GET") {
    cabeceras.set("Content-Type", "application/json");
    init.body = JSON.stringify(opciones.cuerpo);
  }
  const camino = ruta.startsWith("/api/auth/") ? ruta : `/api/auth${ruta}`;
  return inst.manejar(new Request(`${inst.config.urlWeb}${camino}`, init));
}

/** `nombre=valor` de cada `Set-Cookie` de la respuesta, unidos con `; ` (lo que el navegador devolvería). */
export function cookieDe(respuesta: Response): string {
  return respuesta.headers
    .getSetCookie()
    .map((c) => c.split(";")[0])
    .filter((par) => !par.endsWith("="))
    .join("; ");
}

export type CorreoDelBuzon = { destinatario: string; asunto: string; tipo: string; enlaces: string[] };

/** Los correos del buzón de archivos (los `.json`), del más antiguo al más nuevo. */
export async function leerBuzon(carpeta: string): Promise<CorreoDelBuzon[]> {
  const nombres = (await readdir(carpeta)).filter((n) => n.endsWith(".json")).sort();
  const correos: CorreoDelBuzon[] = [];
  for (const nombre of nombres) {
    const registro = JSON.parse(await readFile(join(carpeta, nombre), "utf8")) as CorreoDelBuzon;
    correos.push({ destinatario: registro.destinatario, asunto: registro.asunto, tipo: registro.tipo, enlaces: registro.enlaces });
  }
  return correos;
}

export async function esperarCorreo(inst: Instancia, destinatario: string, tipo: string): Promise<CorreoDelBuzon> {
  const limite = Date.now() + PLAZO_DEL_BUZON_MS;
  for (;;) {
    const hallado = (await leerBuzon(inst.buzon)).filter((c) => c.destinatario === destinatario && c.tipo === tipo).at(-1);
    if (hallado) return hallado;
    if (Date.now() > limite) throw new Error(`No llegó al buzón el correo ${tipo}`);
    await new Promise((resolver) => setTimeout(resolver, ESPERA_DEL_BUZON_MS));
  }
}

export async function consulta<T>(pool: Pool, sql: string, parametros: unknown[] = []): Promise<T[]> {
  return (await pool.query(sql, parametros)).rows as T[];
}

/** Registra la cuenta y abre el enlace de verificación del buzón; devuelve el `id` de `user`. */
export async function registrarYVerificar(inst: Instancia, correo: string, contrasena: string): Promise<string> {
  const registro = await pedir(inst, "/sign-up/email", {
    metodo: "POST",
    ip: ipDePrueba(),
    cuerpo: { name: "Ana Prueba", email: correo, password: contrasena, acepta_terminos: true },
  });
  if (registro.status !== 200) throw new Error(`El registro de prueba respondió ${registro.status}`);
  const [enlace] = (await esperarCorreo(inst, correo, "verificacion")).enlaces;
  const url = new URL(enlace);
  const verificacion = await pedir(inst, url.pathname + url.search, { cookie: cookieDe(registro) }); // el mismo navegador
  if (verificacion.status >= 400) throw new Error(`La verificación de prueba respondió ${verificacion.status}`);
  const [fila] = await consulta<{ id: string }>(inst.pool, 'SELECT id FROM "user" WHERE email = $1', [correo]);
  return fila.id;
}

export async function entrar(inst: Instancia, correo: string, contrasena: string): Promise<{ respuesta: Response; cookie: string }> {
  const respuesta = await pedir(inst, "/sign-in/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { email: correo, password: contrasena } });
  return { respuesta, cookie: cookieDe(respuesta) };
}

/** `md5` de las filas ordenadas de cada tabla de `better_auth`: dos huellas iguales son dos estados iguales. */
export async function huellaBetterAuth(pool: Pool): Promise<Record<string, string>> {
  const tablas = await consulta<{ table_name: string }>(
    pool,
    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'better_auth' AND table_type = 'BASE TABLE' ORDER BY table_name",
  );
  const huella: Record<string, string> = {};
  for (const { table_name: tabla } of tablas) {
    const nombre = `"${tabla.replaceAll('"', '""')}"`;
    const [fila] = await consulta<{ huella: string }>(
      pool,
      `SELECT md5(coalesce(string_agg(t::text, '|' ORDER BY t::text), '')) AS huella FROM better_auth.${nombre} t`,
    );
    huella[tabla] = fila.huella;
  }
  return huella;
}

/** Marca a un usuario como super-admin con la conexión de migraciones, la única que la decisión 5.2 deja pasar. */
export async function superAdmin(authUserId: string): Promise<void> {
  const base = new URL(inject("bdWebUrl")).pathname.slice(1);
  execFileSync("uv", ["run", "--frozen", "python", "-m", "infra.local.base_para_vitest", "super-admin", "--base", base, "--usuario", authUserId], {
    cwd: RAIZ_REPO,
    stdio: ["ignore", "pipe", "pipe"],
  });
}

function pythonDeBase(...argumentos: string[]): string {
  return execFileSync("uv", ["run", "--frozen", "python", "-m", "infra.local.base_para_vitest", ...argumentos], {
    cwd: RAIZ_REPO,
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
  });
}

/** Crea una empresa con la persona como Administradora activa, con la conexión de migraciones; devuelve el id de la empresa. */
export function hacerAdministrador(authUserId: string): string {
  const base = new URL(inject("bdWebUrl")).pathname.slice(1);
  const salida = pythonDeBase("administrador", "--base", base, "--usuario", authUserId).trim().split(String.fromCharCode(10));
  return (JSON.parse(salida[salida.length - 1]) as { empresa_id: string }).empresa_id;
}

/** Da de baja a la persona como lo hace la web (`app.borrar_cuenta_usuario`): `abasto_auth` no puede borrar a quien aún es Administrador. */
export function darDeBaja(authUserId: string): void {
  const base = new URL(inject("bdWebUrl")).pathname.slice(1);
  pythonDeBase("dar-de-baja", "--base", base, "--usuario", authUserId);
}

export type FilaDeAuditoria = { empresa_id: string | null; actor_tipo: string; detalle: Record<string, unknown> };

/** Las filas de `abasto.auditoria` de esa acción sobre la persona, leídas con la conexión de migraciones (la web no puede leerlas). */
export function auditoriaDe(authUserId: string, accion: string): FilaDeAuditoria[] {
  const base = new URL(inject("bdWebUrl")).pathname.slice(1);
  const salida = pythonDeBase("auditoria", "--base", base, "--usuario", authUserId, "--accion", accion).trim().split(String.fromCharCode(10));
  return JSON.parse(salida[salida.length - 1]) as FilaDeAuditoria[];
}

/** Borra las cuentas de prueba cuyo correo empieza con `prefijo` (lo demás cae por las claves foráneas). */
export async function borrarCuentas(pool: Pool, prefijo: string): Promise<void> {
  await pool.query('DELETE FROM "user" WHERE email LIKE $1', [`${prefijo}%`]);
}
