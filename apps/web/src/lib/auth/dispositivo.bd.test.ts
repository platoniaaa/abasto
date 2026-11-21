import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

import { RUTA_DISPOSITIVO } from "./dispositivo";
import { borrarCuentas, correoDePrueba, instanciaDePrueba, pedir, registrarYVerificar, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
const CLAVE = "contrasena-de-prueba-01";
const PREFIJO = "t14-dispositivo-";
const llamadas: { url: string; init: RequestInit }[] = [];
const fetchReal = globalThis.fetch;

beforeAll(async () => {
  inst = await instanciaDePrueba();
  // Solo se intercepta la API de Abasto (no corre en estas pruebas); lo demás va al fetch real.
  vi.stubGlobal("fetch", async (url: string | URL | Request, init?: RequestInit) => {
    const texto = String(url instanceof Request ? url.url : url);
    if (texto.startsWith(inst.config.urlApi)) {
      llamadas.push({ url: texto, init: init ?? {} });
      return new Response(null, { status: 204 });
    }
    return fetchReal(url, init);
  });
});
afterAll(async () => {
  vi.unstubAllGlobals();
  await borrarCuentas(inst.pool, PREFIJO);
  await inst.pool.end();
});

const payload = (autorizacion: string | null) =>
  JSON.parse(Buffer.from((autorizacion ?? "").replace("Bearer ", "").split(".")[1] ?? "", "base64url").toString("utf8")) as {
    sub: string;
    aud: string;
    emp: string | null;
  };

describe("aviso de dispositivo nuevo: lo anota el servidor de Better Auth en toda entrada (proto/correos)", () => {
  it("entrar directo contra /api/auth (sin la pantalla de la web) anota el dispositivo con la IP del proxy", async () => {
    const correo = correoDePrueba("dispositivo-entrada");
    const id = await registrarYVerificar(inst, correo, CLAVE); // verificar el correo abre una sesión: también anota
    expect(llamadas.map((l) => l.url)).toEqual([`${inst.config.urlApi}${RUTA_DISPOSITIVO}`]);
    llamadas.length = 0;

    const errada = await pedir(inst, "/sign-in/email", { metodo: "POST", ip: "198.51.100.7", cuerpo: { email: correo, password: "otra-clave-errada-01" } });
    expect(errada.status).toBe(401);
    expect(llamadas).toEqual([]); // una contraseña errada no anota nada

    const r = await pedir(inst, "/sign-in/email", { metodo: "POST", ip: "198.51.100.7", cuerpo: { email: correo, password: CLAVE } });
    expect(r.status).toBe(200);
    expect(llamadas).toHaveLength(1);
    const { init } = llamadas[0]!;
    expect(JSON.parse(init.body as string)).toEqual({ agente: "", ip: "198.51.100.7" });
    const datos = payload(new Headers(init.headers).get("Authorization"));
    expect(datos.sub).toBe(id);
    expect(datos.aud).toBe("abasto-api");
    expect(datos.emp).toBeNull(); // aún sin empresa: el aviso es de la cuenta

    llamadas.length = 0;
    await pedir(inst, "/get-session", { cookie: r.headers.getSetCookie().map((c) => c.split(";")[0]).join("; ") });
    expect(llamadas).toEqual([]); // leer la sesión no es entrar
  });
});
