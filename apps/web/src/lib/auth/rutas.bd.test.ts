import { readFileSync } from "node:fs";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { RUTAS_PERMITIDAS } from "./rutas";
import { borrarCuentas, correoDePrueba, entrar, huellaBetterAuth, instanciaDePrueba, pedir, registrarYVerificar, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
let cookie: string;
const PREFIJO = "t14-rutas-";

beforeAll(async () => {
  inst = await instanciaDePrueba({ google: { clientId: "id-simulado", clientSecret: "secreto-simulado" } });
  const correo = correoDePrueba("rutas");
  await registrarYVerificar(inst, correo, "contrasena-de-prueba-01");
  cookie = (await entrar(inst, correo, "contrasena-de-prueba-01")).cookie;
});
afterAll(async () => {
  await borrarCuentas(inst.pool, PREFIJO);
  await inst.pool.end();
});

function rutasRegistradas(): Array<{ metodo: string; ruta: string }> {
  const desdeApi = Object.values(inst.auth.api as Record<string, { path?: string; options?: { method?: string | string[] } }>)
    .filter((e) => e.path)
    .flatMap((e) => [e.options?.method ?? "GET"].flat().map((metodo) => ({ metodo, ruta: e.path as string })));
  const paquetes = JSON.parse(readFileSync(new URL("../../../../../package-lock.json", import.meta.url), "utf8")).packages as Record<string, { version: string }>;
  const version = (paquetes["node_modules/better-auth"] ?? paquetes["apps/web/node_modules/better-auth"]).version;
  const desdeListado = readFileSync(new URL(`../../../pruebas/rutas_better_auth_${version}.txt`, import.meta.url), "utf8")
    .split("\n").map((l) => l.split("\t")).filter((c) => c.length === 3 && c[1].startsWith("/"))
    .flatMap(([metodos, ruta]) => metodos.split(",").map((metodo) => ({ metodo, ruta })));
  return [...desdeApi, ...desdeListado];
}
const concreta = (ruta: string) => ruta.replace(":id", "github").replace(":token", "x");
const permitida = (metodo: string, ruta: string) =>
  RUTAS_PERMITIDAS.some((r) => r.metodo === metodo && concreta(r.ruta) === concreta(ruta) && ruta !== "/callback/:id");

describe("RF-SEG-033.CA1 · lo que no está en la lista responde 404 sin cambiar filas", () => {
  it("RF-SEG-033.CA1, RF-SEG-033.CA2, RF-BD-026.CA5 · test_rutas_fuera_de_la_lista_responden_404", async () => {
    const extra = ["/admin/ban-user", "/admin/impersonate-user", "/admin/set-role", "/organization/create", "/organization/invite-member",
      "/organization/accept-invitation", "/update-user", "/change-email", "/delete-user", "/verify-password", "/two-factor/disable",
      "/token", "/error", "/ok", "/Sign-In/Email", "/sign-in/email/", "//sign-in/email", "/sign-in/%65mail"];
    const casos = [...rutasRegistradas().filter((r) => !permitida(r.metodo, r.ruta)), ...extra.flatMap((ruta) => ["GET", "POST"].map((metodo) => ({ metodo, ruta })))];
    for (const ruta of ["/sign-in/email", "/jwks", "/get-session"]) for (const metodo of ["PUT", "PATCH", "DELETE"]) casos.push({ metodo, ruta });
    expect(casos.length).toBeGreaterThan(60);
    const antes = await huellaBetterAuth(inst.pool);
    for (const { metodo, ruta } of casos) {
      const r = await pedir(inst, concreta(ruta), { metodo, cookie, cuerpo: metodo === "GET" ? undefined : { userId: "x", role: "admin", name: "Otra", email: "otra@abasto.test" } });
      expect(r.status, `${metodo} ${ruta}`).toBe(404);
      expect((await r.json()).error.codigo, `${metodo} ${ruta}`).toBe("NO_ENCONTRADO");
    }
    expect(await huellaBetterAuth(inst.pool)).toEqual(antes);
  });

  it("RF-SEG-033.CA1 · las rutas de la lista llegan a Better Auth", async () => {
    expect((await pedir(inst, "/jwks")).status).toBe(200);
    expect((await pedir(inst, "/get-session", { cookie })).status).toBe(200);
    expect((await pedir(inst, "/list-sessions", { cookie })).status).toBe(200);
    expect((await pedir(inst, "/sign-in/email", { metodo: "POST", cuerpo: {} })).status).not.toBe(404);
  });

  it("RF-SEG-033.CA1 · sign-in/social con idToken responde 400 sin crear sesión (sin state ni PKCE)", async () => {
    const antes = await huellaBetterAuth(inst.pool);
    const r = await pedir(inst, "/sign-in/social", { metodo: "POST", cuerpo: { provider: "google", idToken: { token: "x" } } });
    expect(r.status).toBe(400);
    expect((await r.json()).error).toMatchObject({ codigo: "VALIDACION", detalle: { accion: "solo_flujo_con_redireccion" } });
    expect(r.headers.getSetCookie()).toEqual([]);
    expect(await huellaBetterAuth(inst.pool)).toEqual(antes);
    expect((await pedir(inst, "/sign-in/social", { metodo: "POST", cuerpo: { provider: "google", disableRedirect: true } })).status).toBe(200);
  });

  it("RF-SEG-018.CA2 · una escritura con otro Origin o sin Origin responde 403 sin cambiar filas", async () => {
    const antes = await huellaBetterAuth(inst.pool);
    for (const origen of ["https://otro.test", "http://localhost:3001", null]) {
      const r = await pedir(inst, "/sign-out", { metodo: "POST", cookie, origen });
      expect(r.status).toBe(403);
      expect((await r.json()).error).toMatchObject({ codigo: "SIN_PERMISO", detalle: { accion: "origen_no_permitido" } });
    }
    expect(await huellaBetterAuth(inst.pool)).toEqual(antes);
    expect((await pedir(inst, "/get-session", { cookie, origen: "https://otro.test" })).status).toBe(200); // GET no escribe
  });
});
