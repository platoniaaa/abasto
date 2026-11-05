import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { claveCorreoCuenta } from "./tasa";
import { borrarCuentas, consulta, correoDePrueba, instanciaDePrueba, ipDePrueba, leerBuzon, pedir, registrarYVerificar, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
beforeAll(async () => { inst = await instanciaDePrueba(); });
afterAll(async () => { await borrarCuentas(inst.pool, "t14-tasa-"); await inst.pool.end(); });

describe("RF-SEG-017.CA1 · límites de tasa de Better Auth en la base", () => {
  it("RF-SEG-017.CA1 · el sexto ingreso del minuto desde la misma IP responde 429 con Retry-After", async () => {
    const ip = ipDePrueba();
    const correo = correoDePrueba("tasa-ingreso");
    for (let i = 0; i < 5; i++) {
      expect((await pedir(inst, "/sign-in/email", { metodo: "POST", ip, cuerpo: { email: correo, password: `equivocada-${i}-000` } })).status).toBe(401);
    }
    const r = await pedir(inst, "/sign-in/email", { metodo: "POST", ip, cuerpo: { email: correo, password: "equivocada-6-000" } });
    expect(r.status).toBe(429);
    const espera = Number(r.headers.get("Retry-After"));
    expect(espera).toBeGreaterThan(0);
    expect(espera).toBeLessThanOrEqual(60);
    expect((await r.json()).error).toMatchObject({
      codigo: "DEMASIADAS_SOLICITUDES", mensaje: `Hiciste muchas solicitudes seguidas. Espera ${espera} segundos y vuelve a intentar.`,
    });
    expect(await consulta(inst.pool, 'SELECT count(*)::int AS n FROM "rateLimit" WHERE key LIKE $1', [`%${ip}%`])).not.toEqual([{ n: 0 }]);
    expect((await pedir(inst, "/sign-in/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { email: correo, password: "x-000000000" } })).status).toBe(401);
  });

  it("RF-SEG-017.CA1 · una petición sin IP también cuenta (decisión 14.7)", async () => {
    const correo = correoDePrueba("tasa-sin-ip");
    const estados: number[] = [];
    for (let i = 0; i < 6; i++) estados.push((await pedir(inst, "/sign-in/email", { metodo: "POST", ip: "", cuerpo: { email: correo, password: `x-${i}-0000000` } })).status);
    expect(estados.at(-1)).toBe(429);
  });

  it("RF-SEG-017.CA1 · el reenvío de la verificación y 'Ya tienes una cuenta' cuentan 3 por hora por destinatario, sin delatarlo", async () => {
    const correo = correoDePrueba("tasa-correo");
    await registrarYVerificar(inst, correo, "contrasena-de-prueba-01");
    const respuestas: string[] = [];
    for (let i = 0; i < 5; i++) {
      const r = await pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { name: "Ana Prueba", email: correo, password: "contrasena-de-prueba-01", acepta_terminos: true } });  // gitleaks:allow (valor sintético de prueba)
      respuestas.push(`${r.status} ${await r.text()}`);
    }
    expect(new Set(respuestas).size).toBe(1);
    expect((await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "ya_tienes_cuenta")).toHaveLength(3);
    const [fila] = await consulta<{ key: string; count: number }>(inst.pool, 'SELECT key, count FROM "rateLimit" WHERE key = $1', [claveCorreoCuenta("correo-cuenta", correo)]);
    expect(fila.count).toBe(5);
    expect(fila.key).toMatch(/^correo-cuenta:[0-9a-f]{64}$/);
    expect(fila.key).not.toContain("abasto.test");
  });
});
