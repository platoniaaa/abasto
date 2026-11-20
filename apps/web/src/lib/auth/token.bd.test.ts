import { createPublicKey, randomUUID, verify } from "node:crypto";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { borrarCuentas, consulta, correoDePrueba, entrar, instanciaDePrueba, pedir, registrarYVerificar, type Instancia } from "./pruebas/utiles";

let inst: Instancia;
let cookie: string;
let userId: string;
const CORREO = correoDePrueba("token");
beforeAll(async () => {
  inst = await instanciaDePrueba();
  userId = await registrarYVerificar(inst, CORREO, "contrasena-de-prueba-01");
  cookie = (await entrar(inst, CORREO, "contrasena-de-prueba-01")).cookie;
});
afterAll(async () => { await borrarCuentas(inst.pool, "t14-token-"); await inst.pool.end(); });

const partes = (token: string) => token.split(".").map((p, i) => (i < 2 ? JSON.parse(Buffer.from(p, "base64url").toString("utf8")) : p));

describe("RF-ARQ-005.CA1 · el token EdDSA de 5 min para la API", () => {
  it("RF-ARQ-005.CA1 trae exactamente iss, aud, sub, sid, emp, sa, reauth_en, mfa, mfa_en, iat, exp y jti", async () => {
    const { token } = await inst.auth.api.getToken({ headers: new Headers({ cookie }) });
    const [cabecera, payload] = partes(token);
    expect(cabecera.alg).toBe("EdDSA");
    expect(Object.keys(payload).sort()).toEqual(["aud", "emp", "exp", "iat", "iss", "jti", "mfa", "mfa_en", "reauth_en", "sa", "sid", "sub"]);
    // Sin código de la segunda clave verificado en la sesión, `mfa` es falso (B10).
    expect(payload).toMatchObject({ iss: "http://localhost:3000", aud: "abasto-api", sub: userId, emp: null, sa: false, mfa: false, mfa_en: null });
    expect(payload.exp - payload.iat).toBe(300);
    expect(token).not.toContain(Buffer.from(CORREO).toString("base64url").slice(0, 12));
    expect(JSON.stringify(payload)).not.toMatch(/t14-token|Ana Prueba|"role"|"email"|"name"/);
  });

  it("RF-ARQ-005.CA1 la firma se verifica con la clave pública de /jwks (Ed25519)", async () => {
    const { token } = await inst.auth.api.getToken({ headers: new Headers({ cookie }) });
    const { keys } = await (await pedir(inst, "/jwks")).json();
    const clave = keys.find((k: { kid: string }) => k.kid === partes(token)[0].kid);
    expect(clave).toMatchObject({ kty: "OKP", crv: "Ed25519" });
    expect(clave.d).toBeUndefined();
    const [c, p, firma] = token.split(".");
    expect(verify(null, Buffer.from(`${c}.${p}`), createPublicKey({ key: clave, format: "jwk" }), Buffer.from(firma, "base64url"))).toBe(true);
  });

  it("RF-ARQ-005.CA1 emp es la organización activa después de set-active", async () => {
    const empresa = randomUUID();
    await consulta(inst.pool, "INSERT INTO organization (id, name, slug, \"createdAt\") VALUES ($1, 'Ferretería Prueba Uno SpA', $1, now())", [empresa]);
    await consulta(inst.pool, "INSERT INTO member (id, \"organizationId\", \"userId\", role, \"createdAt\") VALUES ($1, $2, $3, 'administrador', now())", [randomUUID(), empresa, userId]);
    expect((await pedir(inst, "/organization/set-active", { metodo: "POST", cookie, cuerpo: { organizationId: empresa } })).status).toBe(200);
    const { token } = await inst.auth.api.getToken({ headers: new Headers({ cookie }) });
    expect(partes(token)[1].emp).toBe(empresa);
    await consulta(inst.pool, "DELETE FROM organization WHERE id = $1", [empresa]);
  });

  it("RF-ARQ-005.CA2 get-session no entrega el token y /token no existe por HTTP", async () => {
    const r = await pedir(inst, "/get-session", { cookie });
    expect(r.headers.get("set-auth-jwt")).toBeNull();
    expect(await r.text()).not.toMatch(/eyJ[\w-]+\.[\w-]+\.[\w-]+/);
    expect((await pedir(inst, "/token", { cookie })).status).toBe(404);
  });

  it("RF-SEG-009.CA4 RNF-SEG-001.CA4 la clave privada de jwks está cifrada en la base", async () => {
    const filas = await consulta<{ publicKey: string; privateKey: string }>(inst.pool, 'SELECT "publicKey", "privateKey" FROM jwks');
    expect(filas.length).toBeGreaterThan(0);
    for (const f of filas) {
      expect(JSON.parse(f.publicKey).crv).toBe("Ed25519");
      // better-auth 1.7.10 guarda la clave cifrada como un texto JSON (hexadecimal opaco), nunca como el objeto JWK.
      expect(typeof JSON.parse(f.privateKey)).toBe("string");
      expect(f.privateKey).toMatch(/^"[0-9a-f]+"$/);
      expect(f.privateKey).not.toMatch(/"d"|"kty"|PRIVATE KEY/);
    }
  });
});
