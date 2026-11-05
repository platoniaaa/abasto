// Los demás casos de 06 RF-SEG-013 (contraseña, bloqueo, restablecimiento, hash) son de la Tarea 14c, que completa este archivo.
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { RESPUESTA_REGISTRO } from "./manejador";
import { borrarCuentas, consulta, correoDePrueba, entrar, instanciaDePrueba, ipDePrueba, leerBuzon, pedir, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
const CLAVE = "contrasena-de-prueba-01";
const PREFIJO = "t14-cuenta-";
beforeAll(async () => { inst = await instanciaDePrueba(); });
afterAll(async () => { await borrarCuentas(inst.pool, PREFIJO); await inst.pool.end(); });

const registrar = (correo: string, password = CLAVE, extra: Record<string, unknown> = { acepta_terminos: true }) =>
  pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { name: "Ana Prueba", email: correo, password, ...extra } });
const usuarios = async (correo: string) => consulta<{ id: string }>(inst.pool, 'SELECT id FROM "user" WHERE email = $1', [correo]);

describe("RF-SEG-013 · registro y verificación", () => {
  it("RF-SEG-013.CA2 · el registro exige verificar el correo con un enlace de 24 h antes de entrar", async () => {
    const correo = correoDePrueba("cuenta-verifica");
    const r = await registrar(correo);
    expect(r.status).toBe(200);
    expect(await r.json()).toEqual(RESPUESTA_REGISTRO);
    expect(r.headers.get("set-cookie")).toBeNull();
    // `terminos_version` lo fija la Tarea 14c (decisión 14.15).
    const fila = (await consulta<{ emailVerified: boolean }>(inst.pool, 'SELECT "emailVerified" FROM "user" WHERE email = $1', [correo]))[0];
    expect(fila).toEqual({ emailVerified: false });
    const entrada = await entrar(inst, correo, CLAVE);
    expect(entrada.respuesta.status).toBe(403);
    expect((await entrada.respuesta.json()).error.codigo).toBe("CORREO_NO_VERIFICADO");
    const [enlace] = (await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "verificacion")[0].enlaces;
    const token = new URL(enlace).searchParams.get("token") as string;
    const datos = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString("utf8"));
    expect(datos.exp - datos.iat).toBe(86400);
    expect((await pedir(inst, new URL(enlace).pathname + new URL(enlace).search)).status).toBe(302);
    expect((await entrar(inst, correo, CLAVE)).respuesta.status).toBe(200);
  });

  it("RF-SEG-013.CA4 · test_registro_con_correo_existente_no_revela_la_cuenta", async () => {
    const correo = correoDePrueba("cuenta-existe");
    const nueva = await registrar(correo);
    const repetida = await registrar(` ${correo.toUpperCase()} `);
    expect([repetida.status, await repetida.text()]).toEqual([nueva.status, JSON.stringify(RESPUESTA_REGISTRO)]);
    expect([...repetida.headers.keys()].filter((k) => k !== "date").sort()).toEqual([...nueva.headers.keys()].filter((k) => k !== "date").sort());
    expect(await usuarios(correo)).toHaveLength(1);
    const aviso = (await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "ya_tienes_cuenta");
    expect(aviso).toHaveLength(1);
    expect(aviso[0].asunto).toBe("Ya tienes una cuenta en Abasto");
    expect(aviso[0].enlaces).toEqual(["http://localhost:3000/entrar", "http://localhost:3000/recuperar-contrasena"]);
  });

  it("RF-SEG-013.CA4 · test_registro_con_cuerpo_invalido_da_lo_mismo_exista_o_no_la_cuenta", async () => {
    const correo = correoDePrueba("cuenta-cuerpo-invalido");
    await registrar(correo);
    const invalidos: Record<string, unknown>[] = [
      { email: correo, password: CLAVE },
      { name: 7, email: correo, password: CLAVE },
      { name: "Ana", email: correo },
    ];
    for (const cuerpo of invalidos) {
      const post = (email: string) => pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { ...cuerpo, ...(cuerpo.email ? { email } : {}) } });
      const existente = await post(correo);
      const nueva = await post(correoDePrueba("cuenta-cuerpo-nuevo"));
      expect(existente.status).toBe(422);
      expect([existente.status, await existente.text()].map((v) => String(v).replace(/"traza_id":"[^"]*"/, ""))).toEqual(
        [nueva.status, await nueva.text()].map((v) => String(v).replace(/"traza_id":"[^"]*"/, "")),
      );
    }
    const conEspacios = await pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { name: "Ana", email: `  ${correo.toUpperCase()} `, password: CLAVE } });
    expect([conEspacios.status, await conEspacios.text()]).toEqual([200, JSON.stringify(RESPUESTA_REGISTRO)]);
    const sinArroba = await registrar("sin arroba");
    expect(sinArroba.status).toBe(422);
  });

  it("RF-API-003.CA3 · test_registro_invalido_marca_el_campo_sin_copiar_el_mensaje_de_better_auth", async () => {
    const ok = { name: "Ana", email: correoDePrueba("cuenta-campos"), password: CLAVE };
    const casos: [Record<string, unknown>, string, string][] = [
      [{ ...ok, name: undefined }, "name", "REQUERIDO"],
      [{ ...ok, name: "   " }, "name", "REQUERIDO"],
      [{ ...ok, name: 7 }, "name", "FORMATO_INVALIDO"],
      [{ ...ok, email: undefined }, "email", "REQUERIDO"],
      [{ ...ok, email: "sin arroba" }, "email", "FORMATO_INVALIDO"],
      [{ ...ok, password: undefined }, "password", "REQUERIDO"],
    ];
    for (const [cuerpo, campo, codigo] of casos) {
      const r = await pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo });
      expect(r.status).toBe(422);
      const texto = await r.text();
      const error = JSON.parse(texto).error;
      expect(error.codigo).toBe("VALIDACION");
      expect(error.campos).toEqual([{ campo, codigo, mensaje: expect.stringMatching(/^Este dato /) }]);
      expect(texto).not.toMatch(/Invalid|expected|received/);
    }
    expect(await usuarios(ok.email)).toHaveLength(0);
  });
});
