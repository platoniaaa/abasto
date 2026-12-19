import { createHash } from "node:crypto";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { RESPUESTA_REGISTRO } from "./manejador";
import {
  auditoriaDe, borrarCuentas, consulta, cookieDe, correoDePrueba, entrar, esperarCorreo, instanciaDePrueba, ipDePrueba, leerBuzon, pedir,
  hacerAdministrador, darDeBaja, registrarYVerificar, superAdmin, type Instancia,
} from "./pruebas/utiles";

let inst: Instancia;
const CLAVE = "contrasena-de-prueba-01";
const PREFIJO = "t14-cuenta-";
beforeAll(async () => { inst = await instanciaDePrueba(); });
afterAll(async () => { await borrarCuentas(inst.pool, PREFIJO); await inst.pool.end(); });

const registrar = (correo: string, password = CLAVE, extra: Record<string, unknown> = { acepta_terminos: true }) =>
  pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { name: "Ana Prueba", email: correo, password, ...extra } });
const usuarios = async (correo: string) => consulta<{ id: string }>(inst.pool, 'SELECT id FROM "user" WHERE email = $1', [correo]);
// Con `verification.storeIdentifier: "hashed"` (decisión 14.12) el identificador se guarda como sha256 en base64url.
const identificadorGuardado = (identificador: string) => createHash("sha256").update(identificador).digest("base64url");

describe("RF-SEG-013 · registro, verificación, bloqueo y restablecimiento", () => {
  it("RF-SEG-013.CA2 · el registro exige verificar el correo con un enlace de 24 h antes de entrar", async () => {
    const correo = correoDePrueba("cuenta-verifica");
    const r = await registrar(correo);
    expect(r.status).toBe(200);
    expect(await r.json()).toEqual(RESPUESTA_REGISTRO);
    expect(r.headers.getSetCookie()).toHaveLength(1); // la prueba de la contraseña, no una sesión
    expect(cookieDe(r)).toMatch(/^abasto_prueba_registro=[0-9a-f]{64}$/);
    const fila = (await consulta<{ emailVerified: boolean; terminos_version: string }>(inst.pool, 'SELECT "emailVerified", terminos_version FROM "user" WHERE email = $1', [correo]))[0];
    expect(fila).toEqual({ emailVerified: false, terminos_version: "2" });
    const entrada = await entrar(inst, correo, CLAVE);
    expect(entrada.respuesta.status).toBe(403);
    expect((await entrada.respuesta.json()).error.codigo).toBe("CORREO_NO_VERIFICADO");
    const [enlace] = (await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "verificacion")[0].enlaces;
    const token = new URL(enlace).searchParams.get("token") as string;
    const datos = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString("utf8"));
    expect(datos.exp - datos.iat).toBe(86400);
    const verificacion = await pedir(inst, new URL(enlace).pathname + new URL(enlace).search, { cookie: cookieDe(r) });
    expect(verificacion.status).toBe(302);
    expect(cookieDe(verificacion)).toMatch(/session_token=/); // decisión 14.21: verificar el correo abre la sesión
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
      { email: correo, password: CLAVE, acepta_terminos: true },
      { name: 7, email: correo, password: CLAVE, acepta_terminos: true },
      { name: "Ana", email: correo, acepta_terminos: true },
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
    const conEspacios = await pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { name: "Ana", email: `  ${correo.toUpperCase()} `, password: CLAVE, acepta_terminos: true } });
    expect([conEspacios.status, await conEspacios.text()]).toEqual([200, JSON.stringify(RESPUESTA_REGISTRO)]);
    const sinArroba = await registrar("sin arroba");
    expect(sinArroba.status).toBe(422);
  });

  it("RF-SEG-013.CA1 · la contraseña corta, larga o igual al correo no crea la cuenta y no distingue si existe", async () => {
    const correo = correoDePrueba("cuenta-clave");
    for (const password of ["123456789", correo, "a".repeat(129)]) {
      const r = await registrar(correo, password);
      expect(r.status).toBe(422);
      expect((await r.json()).error.campos[0].campo).toBe("password");
    }
    expect(await usuarios(correo)).toHaveLength(0);
    const sinTerminos = await registrar(correo, CLAVE, {});
    expect(sinTerminos.status).toBe(422);
    expect((await sinTerminos.json()).error.campos[0]).toMatchObject({
      campo: "acepta_terminos", mensaje: "Para crear tu cuenta tienes que aceptar los Términos y la Política de privacidad.",
    });
  });

  it("RF-SEG-013.CA3, RF-SEG-013.CA4 · diez contraseñas erradas bloquean 15 minutos con el mismo mensaje y un correo", async () => {
    const correo = correoDePrueba("cuenta-bloqueo");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    const errada = { codigo: "CREDENCIALES_INVALIDAS", mensaje: "El correo o la contraseña no son correctos." };
    for (let i = 1; i <= 10; i++) {
      const r = await entrar(inst, correo, `equivocada-${i}-000`);
      expect(r.respuesta.status).toBe(401);
      expect((await r.respuesta.json()).error).toMatchObject(errada);
    }
    const [fila] = await consulta<{ intentos: number; minutos: number }>(inst.pool,
      "SELECT intentos, (extract(epoch FROM bloqueado_hasta - now()) / 60)::float8 AS minutos FROM bloqueo_ingreso WHERE auth_user_id = $1", [id]);
    expect(fila.intentos).toBe(10);
    expect(fila.minutos).toBeGreaterThan(14.9);
    expect(fila.minutos).toBeLessThanOrEqual(15);
    const correcta = await entrar(inst, correo, CLAVE);
    expect(correcta.respuesta.status).toBe(401);
    expect((await correcta.respuesta.json()).error).toMatchObject(errada);
    const inexistente = await entrar(inst, correoDePrueba("cuenta-no-existe"), CLAVE);
    expect((await inexistente.respuesta.json()).error).toMatchObject(errada);
    const avisos = (await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "bloqueo_por_intentos");
    expect(avisos).toHaveLength(1);
    expect(avisos[0].asunto).toBe("Bloqueamos tu entrada a Abasto por unos minutos");
    expect(avisos[0].enlaces).toEqual(["http://localhost:3000/recuperar-contrasena"]);
    await consulta(inst.pool, "UPDATE bloqueo_ingreso SET bloqueado_hasta = now() - interval '1 second' WHERE auth_user_id = $1", [id]);
    expect((await entrar(inst, correo, CLAVE)).respuesta.status).toBe(200);
    expect(await consulta(inst.pool, "SELECT 1 FROM bloqueo_ingreso WHERE auth_user_id = $1", [id])).toHaveLength(0);
  });

  it("RF-SEG-013.CA3 · un intento fallido después de vencido el bloqueo vuelve a contar desde 1", async () => {
    const correo = correoDePrueba("cuenta-reinicia");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    for (let i = 1; i <= 10; i++) await entrar(inst, correo, `equivocada-${i}-000`);
    await consulta(inst.pool, "UPDATE bloqueo_ingreso SET bloqueado_hasta = now() - interval '1 second' WHERE auth_user_id = $1", [id]);
    expect((await entrar(inst, correo, "equivocada-11-000")).respuesta.status).toBe(401);
    expect(await consulta(inst.pool, "SELECT intentos, bloqueado_hasta FROM bloqueo_ingreso WHERE auth_user_id = $1", [id])).toEqual([
      { intentos: 1, bloqueado_hasta: null },
    ]);
  });

  it("RF-SEG-013.CA3 · un correo sin cuenta no crea filas de bloqueo", async () => {
    const correo = correoDePrueba("cuenta-fantasma");
    const filas = async () => (await consulta<{ n: number }>(inst.pool, "SELECT count(*)::int AS n FROM bloqueo_ingreso"))[0].n;
    const antes = await filas();
    for (let i = 0; i < 10; i++) {
      const r = await entrar(inst, correo, `equivocada-${i}-000`);
      expect(r.respuesta.status).toBe(401); // y no 500: la clave foránea de bloqueo_ingreso no se debe tocar
      expect((await r.respuesta.json()).error.codigo).toBe("CREDENCIALES_INVALIDAS");
    }
    expect(await filas()).toBe(antes);
  });

  it("RF-SEG-013.CA4 · una contraseña de más de 128 caracteres responde igual a una errada: cuenta bloqueada, normal o inexistente", async () => {
    const larga = "a".repeat(129);
    const normal = correoDePrueba("cuenta-larga-normal");
    const bloqueada = correoDePrueba("cuenta-larga-bloqueada");
    const idNormal = await registrarYVerificar(inst, normal, CLAVE);
    const idBloqueada = await registrarYVerificar(inst, bloqueada, CLAVE);
    for (let i = 1; i <= 10; i++) await entrar(inst, bloqueada, `equivocada-${i}-000`);
    const intentos = async (id: string) => (await consulta<{ intentos: number }>(inst.pool, "SELECT intentos FROM bloqueo_ingreso WHERE auth_user_id = $1", [id]))[0]?.intentos;
    expect(await intentos(idBloqueada)).toBe(10);
    const cuerpos: string[] = [];
    for (const correo of [bloqueada, normal, correoDePrueba("cuenta-larga-fantasma")]) {
      const r = (await entrar(inst, correo, larga)).respuesta;
      expect(r.status).toBe(401);
      const { error } = await r.json();
      expect(error).toMatchObject({ codigo: "CREDENCIALES_INVALIDAS", mensaje: "El correo o la contraseña no son correctos." });
      cuerpos.push(JSON.stringify({ ...error, traza_id: null }));
    }
    expect(new Set(cuerpos).size).toBe(1);
    expect(await intentos(idBloqueada)).toBe(10); // una cuenta bloqueada no suma
    expect(await intentos(idNormal)).toBe(1); // una errada más
  });

  it("RF-SEG-013.CA3 · diez intentos fallidos de un Administrador dejan sesion.bloqueo_por_intentos en su empresa", async () => {
    const correo = correoDePrueba("cuenta-audita-admin");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    const empresa = hacerAdministrador(id);
    for (let i = 1; i <= 9; i++) await entrar(inst, correo, `equivocada-${i}-000`);
    expect(auditoriaDe(id, "sesion.bloqueo_por_intentos")).toEqual([]); // todavía no está bloqueada
    await entrar(inst, correo, "equivocada-10-000");
    expect(auditoriaDe(id, "sesion.bloqueo_por_intentos")).toEqual([{ empresa_id: empresa, actor_tipo: "sistema", detalle: { intentos: 10 } }]);
    expect(auditoriaDe(id, "super_admin.inicio_sesion")).toEqual([]);
    darDeBaja(id); // la web no puede borrar a quien aún administra una empresa: la baja pasa por la función de la puerta
  });

  it("RF-SEG-013.CA3 · diez intentos fallidos del super-admin dejan una fila sin empresa y sus intentos fallidos", async () => {
    const correo = correoDePrueba("cuenta-audita-super");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    await superAdmin(id);
    for (let i = 1; i <= 10; i++) await entrar(inst, correo, `equivocada-${i}-000`);
    expect(auditoriaDe(id, "sesion.bloqueo_por_intentos")).toEqual([{ empresa_id: null, actor_tipo: "sistema", detalle: { intentos: 10 } }]);
    expect(auditoriaDe(id, "super_admin.inicio_sesion").map((f) => [f.actor_tipo, f.detalle])).toEqual(
      Array.from({ length: 10 }, (_, i) => ["sistema", { resultado: "fallido", intentos: i + 1 }]),
    );
  });

  it("RF-SEG-013.CA3 · una persona sin rol de Administrador o super-admin se bloquea sin dejar fila de auditoría", async () => {
    const correo = correoDePrueba("cuenta-audita-nadie");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    for (let i = 1; i <= 10; i++) await entrar(inst, correo, `equivocada-${i}-000`);
    expect(await consulta(inst.pool, "SELECT 1 FROM bloqueo_ingreso WHERE auth_user_id = $1 AND bloqueado_hasta > now()", [id])).toHaveLength(1);
    expect(auditoriaDe(id, "sesion.bloqueo_por_intentos")).toEqual([]);
    expect(auditoriaDe(id, "super_admin.inicio_sesion")).toEqual([]);
  });

  it("RF-SEG-013.CA3, RF-SEG-010.CA4 · la contraseña actual errada de /change-password suma intentos y bloquea la cuenta", async () => {
    const correo = correoDePrueba("cuenta-cambia-bloqueo");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    const cookie = (await entrar(inst, correo, CLAVE)).cookie;
    const cambiar = (actual: string) =>
      pedir(inst, "/change-password", { metodo: "POST", cookie, ip: ipDePrueba(), cuerpo: { currentPassword: actual, newPassword: "contrasena-nueva-0002" } });  // gitleaks:allow (valor sintético de prueba)
    const intentos = async () => (await consulta<{ count: number }>(inst.pool, 'SELECT count FROM "rateLimit" WHERE key = $1', [`reautenticacion:${id}`]))[0]?.count;
    expect((await cambiar("equivocada-1-000")).status).toBe(422);
    expect(await intentos()).toBe(1);
    expect((await cambiar("a".repeat(129))).status).toBe(422); // sobre el tope también es una actual errada
    expect(await intentos()).toBe(2);
    for (let i = 3; i <= 10; i++) expect((await cambiar(`equivocada-${i}-000`)).status).toBe(422);
    expect(await consulta(inst.pool, "SELECT 1 FROM bloqueo_ingreso WHERE auth_user_id = $1 AND bloqueado_hasta > now()", [id])).toHaveLength(1);
    expect((await leerBuzon(inst.buzon)).filter((c) => c.destinatario === correo && c.tipo === "bloqueo_por_intentos")).toHaveLength(1);
    // Bloqueada: ni la contraseña correcta sirve, no suma y la contraseña no cambia.
    expect((await cambiar(CLAVE)).status).toBe(422);
    expect(await intentos()).toBe(10);
    await consulta(inst.pool, "UPDATE bloqueo_ingreso SET bloqueado_hasta = now() - interval '1 second' WHERE auth_user_id = $1", [id]);
    expect((await entrar(inst, correo, CLAVE)).respuesta.status).toBe(200); // la contraseña sigue siendo la de antes
  });

  it("tercera vuelta (#3) · activar la segunda clave con una contraseña errada suma intentos, y bloqueada no la compara", async () => {
    const correo = correoDePrueba("cuenta-activa-bloqueo");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    const cookie = (await entrar(inst, correo, CLAVE)).cookie;
    const activar = (password: string) => pedir(inst, "/two-factor/enable", { metodo: "POST", cookie, ip: ipDePrueba(), cuerpo: { password, issuer: "Abasto" } });
    const intentos = async () => (await consulta<{ count: number }>(inst.pool, 'SELECT count FROM "rateLimit" WHERE key = $1', [`reautenticacion:${id}`]))[0]?.count;
    expect((await activar("equivocada-1-000")).ok).toBe(false);
    expect(await intentos()).toBe(1);
    await consulta(inst.pool, 'UPDATE "rateLimit" SET count = 10 WHERE key = $1', [`reautenticacion:${id}`]);
    const bloqueada = await activar(CLAVE); // la correcta tampoco sirve: responde como una errada
    expect(bloqueada.ok).toBe(false);
    expect(await consulta(inst.pool, 'SELECT 1 FROM "twoFactor" WHERE "userId" = $1', [id])).toHaveLength(0);
  });

  it("cuarta vuelta (T44) · activar la segunda clave con la contraseña correcta limpia los intentos anteriores", async () => {
    const correo = correoDePrueba("cuenta-activa-limpia");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    const cookie = (await entrar(inst, correo, CLAVE)).cookie;
    const activar = (password: string) => pedir(inst, "/two-factor/enable", { metodo: "POST", cookie, ip: ipDePrueba(), cuerpo: { password, issuer: "Abasto" } });
    const intentos = async () => (await consulta<{ count: number }>(inst.pool, 'SELECT count FROM "rateLimit" WHERE key = $1', [`reautenticacion:${id}`]))[0]?.count ?? 0;
    expect((await activar("equivocada-1-000")).ok).toBe(false);
    expect((await activar("equivocada-2-000")).ok).toBe(false);
    expect(await intentos()).toBe(2);
    expect((await activar(CLAVE)).ok).toBe(true);
    expect(await intentos()).toBe(0);
  });

  it("RF-SEG-013.CA3 · una contraseña actual correcta en /change-password limpia los intentos", async () => {
    const correo = correoDePrueba("cuenta-cambia-limpia");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    const cookie = (await entrar(inst, correo, CLAVE)).cookie;
    const cambiar = (actual: string) =>
      pedir(inst, "/change-password", { metodo: "POST", cookie, ip: ipDePrueba(), cuerpo: { currentPassword: actual, newPassword: "contrasena-nueva-0002" } });  // gitleaks:allow (valor sintético de prueba)
    const filas = () => consulta(inst.pool, 'SELECT 1 FROM "rateLimit" WHERE key = $1', [`reautenticacion:${id}`]);
    expect((await cambiar("equivocada-1-000")).status).toBe(422);
    expect(await filas()).toHaveLength(1);
    expect((await cambiar(CLAVE)).status).toBe(200);
    expect(await filas()).toHaveLength(0);
  });

  it("revisión 16-12 · los fallos de un extraño al entrar no bloquean a quien ya tiene la sesión abierta", async () => {
    const correo = correoDePrueba("cuenta-extrano");
    await registrarYVerificar(inst, correo, CLAVE);
    const cookie = (await entrar(inst, correo, CLAVE)).cookie;
    for (let i = 1; i <= 10; i++) await entrar(inst, correo, `equivocada-${i}-000`);
    expect((await entrar(inst, correo, CLAVE)).respuesta.status).toBe(401);
    const cambio = await pedir(inst, "/change-password", { metodo: "POST", cookie, ip: ipDePrueba(), cuerpo: { currentPassword: CLAVE, newPassword: "contrasena-nueva-0002" } });  // gitleaks:allow (valor sintético de prueba)
    expect(cambio.status).toBe(200);
  });

  it("revisión 16-12 · crear una contraseña nueva con el enlace del correo levanta el bloqueo", async () => {
    const correo = correoDePrueba("cuenta-levanta");
    await registrarYVerificar(inst, correo, CLAVE);
    for (let i = 1; i <= 10; i++) await entrar(inst, correo, `equivocada-${i}-000`);
    await pedir(inst, "/request-password-reset", { metodo: "POST", ip: ipDePrueba(), cuerpo: { email: correo, redirectTo: "/restablecer" } });
    const token = new URL((await esperarCorreo(inst, correo, "recuperacion")).enlaces[0]).pathname.split("/").at(-1) as string;
    expect((await pedir(inst, "/reset-password", { metodo: "POST", cuerpo: { token, newPassword: "contrasena-nueva-0002" } })).status).toBe(200);  // gitleaks:allow (valor sintético de prueba)
    expect((await entrar(inst, correo, "contrasena-nueva-0002")).respuesta.status).toBe(200);  // gitleaks:allow (valor sintético de prueba)
  });

  it("revisión 16-12 · la contraseña de quien registró un correo ajeno no sobrevive cuando el dueño lo confirma", async () => {
    const correo = correoDePrueba("cuenta-ajena");
    await registrar(correo); // otra persona, en su navegador
    const enlaces = (await esperarCorreo(inst, correo, "verificacion")).enlaces;
    const dueno = await registrar(correo, "contrasena-del-dueno-01"); // el dueño se registra después: misma respuesta, y su cookie no prueba nada  // gitleaks:allow (valor sintético de prueba)
    expect(cookieDe(dueno)).toMatch(/^abasto_prueba_registro=[0-9a-f]{64}$/);
    const url = new URL(enlaces[0]);
    const verificacion = await pedir(inst, url.pathname + url.search, { cookie: cookieDe(dueno) });
    expect(cookieDe(verificacion)).toMatch(/session_token=/);
    expect((await entrar(inst, correo, CLAVE)).respuesta.status).toBe(401);
    const token = new URL((await esperarCorreo(inst, correo, "crea_tu_contrasena")).enlaces[0]).pathname.split("/").at(-1) as string;
    expect((await pedir(inst, "/reset-password", { metodo: "POST", cuerpo: { token, newPassword: "contrasena-nueva-0002" } })).status).toBe(200);  // gitleaks:allow (valor sintético de prueba)
    expect((await entrar(inst, correo, "contrasena-nueva-0002")).respuesta.status).toBe(200);  // gitleaks:allow (valor sintético de prueba)
  });

  it("revisión 16-12 · repetir el registro con la misma contraseña desde otro navegador sí la conserva", async () => {
    const correo = correoDePrueba("cuenta-repite");
    await registrar(correo);
    const otra = await registrar(correo);
    const url = new URL((await esperarCorreo(inst, correo, "verificacion")).enlaces[0]);
    await pedir(inst, url.pathname + url.search, { cookie: cookieDe(otra) });
    expect((await entrar(inst, correo, CLAVE)).respuesta.status).toBe(200);
  });

  it("revisión 16-12 · un nombre con enlaces, correos o demasiado largo no se registra", async () => {
    const correo = correoDePrueba("cuenta-nombre");
    for (const name of ["Gana en https://premio.cl", "premio.cl", "escribe a x@y.cl", "www.premio", "Ana\nPrueba", "A", "a".repeat(81)]) {
      const r = await pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { name, email: correo, password: CLAVE, acepta_terminos: true } });
      expect([name, r.status]).toEqual([name, 422]);
    }
    expect(await usuarios(correo)).toHaveLength(0);
    const r = await pedir(inst, "/sign-up/email", { metodo: "POST", ip: ipDePrueba(), cuerpo: { name: "María J. Pérez-O'Higgins", email: correo, password: CLAVE, acepta_terminos: true } });
    expect(r.status).toBe(200);
  });

  it("RF-SEG-013.CA5, RF-SEG-010.CA4 · el enlace de restablecimiento dura 1 h, sirve una vez y cierra todas las sesiones", async () => {
    const correo = correoDePrueba("cuenta-recupera");
    await registrarYVerificar(inst, correo, CLAVE);
    const vieja = (await entrar(inst, correo, CLAVE)).cookie;
    const pedido = await pedir(inst, "/request-password-reset", { metodo: "POST", ip: ipDePrueba(), cuerpo: { email: correo, redirectTo: "/recuperar-contrasena/nueva" } });
    const fantasma = await pedir(inst, "/request-password-reset", { metodo: "POST", ip: ipDePrueba(), cuerpo: { email: correoDePrueba("cuenta-no-hay"), redirectTo: "/recuperar-contrasena/nueva" } });
    expect([fantasma.status, await fantasma.text()]).toEqual([pedido.status, await pedido.text()]);
    const enlace = (await esperarCorreo(inst, correo, "recuperacion")).enlaces[0];
    const token = new URL(enlace).pathname.split("/").at(-1) as string;
    const [vence] = await consulta<{ minutos: number }>(inst.pool, "SELECT (extract(epoch FROM \"expiresAt\" - now()) / 60)::float8 AS minutos FROM verification WHERE identifier = $1", [identificadorGuardado(`reset-password:${token}`)]);
    expect(vence.minutos).toBeGreaterThan(59.9);
    expect(vence.minutos).toBeLessThanOrEqual(60);
    expect((await pedir(inst, "/reset-password", { metodo: "POST", cuerpo: { token, newPassword: correo } })).status).toBe(422);
    expect((await pedir(inst, "/reset-password", { metodo: "POST", cuerpo: { token, newPassword: "contrasena-nueva-0002" } })).status).toBe(200);  // gitleaks:allow (valor sintético de prueba)
    expect(await (await pedir(inst, "/get-session", { cookie: vieja })).json()).toBeNull();
    expect((await pedir(inst, "/reset-password", { metodo: "POST", cuerpo: { token, newPassword: "contrasena-nueva-0003" } })).status).toBe(422);  // gitleaks:allow (valor sintético de prueba)
  });

  it("RF-SEG-010.CA4 · cambiar la contraseña cierra las otras sesiones aunque el cuerpo diga que no", async () => {
    const correo = correoDePrueba("cuenta-cambia");
    await registrarYVerificar(inst, correo, CLAVE);
    const a = (await entrar(inst, correo, CLAVE)).cookie;
    const b = (await entrar(inst, correo, CLAVE)).cookie;
    const igualAlCorreo = await pedir(inst, "/change-password", { metodo: "POST", cookie: a, cuerpo: { currentPassword: CLAVE, newPassword: correo } });
    expect(igualAlCorreo.status).toBe(422);
    const r = await pedir(inst, "/change-password", { metodo: "POST", cookie: a, cuerpo: { currentPassword: CLAVE, newPassword: "contrasena-nueva-0002", revokeOtherSessions: false } });  // gitleaks:allow (valor sintético de prueba)
    expect(r.status).toBe(200);
    const nueva = cookieDe(r) || a;
    expect(await (await pedir(inst, "/get-session", { cookie: b })).json()).toBeNull();
    expect(await (await pedir(inst, "/get-session", { cookie: nueva })).json()).not.toBeNull();
    const aviso = await esperarCorreo(inst, correo, "contrasena_cambiada"); // 01 RF-PLAT-006.CA3
    expect(aviso.enlaces).toEqual(["http://localhost:3000/recuperar-contrasena"]);
  });

  it("RF-SEG-011.CA9 · con la segunda clave, cambiar la contraseña no deja ninguna sesión usable, aunque después no se pueda cerrar", async () => {
    const correo = correoDePrueba("cuenta-cambia-2fa");
    const id = await registrarYVerificar(inst, correo, CLAVE);
    const cookie = (await entrar(inst, correo, CLAVE)).cookie;
    await consulta(inst.pool, 'UPDATE "user" SET "twoFactorEnabled" = true WHERE id = $1', [id]);
    // Al activarla, el código marca la sesión (gancho `after`); sin esa marca, cambiar la contraseña se frena (revisión #3).
    await consulta(inst.pool, 'UPDATE session SET segundo_factor_verificado_en = now() WHERE "userId" = $1', [id]);
    const r = await pedir(inst, "/change-password", { metodo: "POST", cookie, cuerpo: { currentPassword: CLAVE, newPassword: "contrasena-nueva-0002" } });  // gitleaks:allow (valor sintético de prueba)
    expect(r.status).toBe(200);
    expect(await consulta(inst.pool, 'SELECT 1 FROM session WHERE "userId" = $1 AND "expiresAt" > now()', [id])).toEqual([]);
    for (const c of [cookie, cookieDe(r)]) expect(await (await pedir(inst, "/get-session", { cookie: c })).json()).toBeNull();
  });

  it("RF-SEG-013.CA6 · la contraseña se guarda solo como hash scrypt y no aparece en el buzón", async () => {
    const correo = correoDePrueba("cuenta-hash");
    await registrarYVerificar(inst, correo, CLAVE);
    const [fila] = await consulta<{ password: string }>(inst.pool,
      "SELECT a.password FROM account a JOIN \"user\" u ON u.id = a.\"userId\" WHERE u.email = $1 AND a.\"providerId\" = 'credential'", [correo]);
    expect(fila.password).toMatch(/^[0-9a-f]+:[0-9a-f]+$/);
    expect(fila.password).not.toContain(CLAVE);
    expect(JSON.stringify(await leerBuzon(inst.buzon))).not.toContain(CLAVE);
  });
});
