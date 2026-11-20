import { describe, expect, it } from "vitest";

import {
  challengeDe, clienteSimulado, configuracionGenericaSimulada, emitirCodigo, firmarCodigo, leerCodigo, validarAutorizacion,
} from "./oauth_simulado";
import { configDePrueba } from "./pruebas/utiles";

const config = configDePrueba({ oauthSimulado: true });
const verificador = "v".repeat(64);
const consulta = (cambios: Record<string, string> = {}) => ({
  client_id: clienteSimulado("google"),
  redirect_uri: "http://localhost:3000/api/auth/callback/google",
  state: "estado",
  code_challenge: challengeDe(verificador),
  code_challenge_method: "S256",
  response_type: "code",
  ...cambios,
});

describe("Proveedor OAuth simulado (solo local)", () => {
  it("solo acepta la URI de retorno de la propia web, PKCE S256 y el cliente simulado", () => {
    expect(validarAutorizacion(config, consulta())?.proveedor).toBe("google");
    for (const malo of <Record<string, string>[]>[
      { redirect_uri: "https://malo.example/api/auth/callback/google" },
      { redirect_uri: "http://localhost:3000/api/auth/callback/google/../x" },
      { code_challenge_method: "plain" },
      { response_type: "token" },
      { client_id: "otro" },
      { state: "" },
    ]) {
      expect(validarAutorizacion(config, consulta(malo)), JSON.stringify(malo)).toBeNull();
    }
    expect(validarAutorizacion(configDePrueba({ oauthSimulado: false }), consulta())).toBeNull();
    expect(validarAutorizacion(configDePrueba({ ambiente: "produccion", oauthSimulado: true }), consulta())).toBeNull();
  });

  it("el código va firmado, vence y exige el verificador PKCE y la misma URI de retorno", async () => {
    const solicitud = validarAutorizacion(config, consulta());
    if (!solicitud) throw new Error("sin solicitud");
    const url = new URL(emitirCodigo(config, solicitud, { correo: "Ana@Ejemplo.cl", nombre: "Ana", verificado: true }));
    expect(url.origin + url.pathname).toBe("http://localhost:3000/api/auth/callback/google");
    expect(url.searchParams.get("state")).toBe("estado");
    const codigo = url.searchParams.get("code") as string;
    expect(leerCodigo(config.secreto, codigo)?.email).toBe("ana@ejemplo.cl");
    expect(leerCodigo("otro-secreto-de-al-menos-32-caracteres-xx", codigo)).toBeNull();
    expect(leerCodigo(config.secreto, `${codigo}x`)).toBeNull();
    expect(leerCodigo(config.secreto, codigo, Date.now() + 10 * 60_000)).toBeNull();
    const [google] = configuracionGenericaSimulada(config);
    const redirectURI = solicitud.redirectUri;
    await expect(google.getToken({ code: codigo, codeVerifier: "otro".repeat(16), redirectURI })).rejects.toThrow();
    await expect(google.getToken({ code: codigo, codeVerifier: verificador, redirectURI: "http://localhost:3000/x" })).rejects.toThrow();
    const tokens = await google.getToken({ code: codigo, codeVerifier: verificador, redirectURI });
    expect(await google.getUserInfo(tokens)).toMatchObject({ email: "ana@ejemplo.cl", emailVerified: true, name: "Ana" });
    const [, microsoft] = configuracionGenericaSimulada(config);
    await expect(microsoft.getToken({ code: codigo, codeVerifier: verificador, redirectURI })).rejects.toThrow();
  });

  it("sin correo verificado, el perfil se rechaza", () => {
    const [google] = configuracionGenericaSimulada(config);
    expect(() => google.mapProfileToUser({ emailVerified: false })).toThrow();
    expect(google.mapProfileToUser({ emailVerified: true })).toEqual({});
    expect(firmarCodigo("s".repeat(32), { p: "google", sub: "x", email: "a@b.cl", name: "a", verificado: true, cc: "c", ru: "r", exp: 1 })).toMatch(/^[\w-]+\.[\w-]+$/);
  });
});
