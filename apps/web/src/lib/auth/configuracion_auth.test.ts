import { describe, expect, it } from "vitest";
import { cookiesSeguras, leerConfiguracionAuth } from "./configuracion_auth";

const BASE = {
  ABASTO_AMBIENTE: "local",
  BETTER_AUTH_URL: "http://localhost:3000",
  BETTER_AUTH_SECRET: "marca-de-posicion-de-prueba-0123456789abcdef",  // gitleaks:allow (valor sintético de prueba)
  BD_WEB_URL: "postgresql://abasto_auth:x@127.0.0.1:55432/abasto",
  API_URL: "http://127.0.0.1:8000",
};

describe("RF-SEG-009.CA1 · configuración de Better Auth desde el entorno", () => {
  it("RF-SEG-009.CA1 lee la configuración y deja Google apagado sin sus dos variables (D17)", () => {
    const config = leerConfiguracionAuth(BASE);
    expect(config).toEqual({
      ambiente: "local",
      urlWeb: "http://localhost:3000",
      secreto: BASE.BETTER_AUTH_SECRET,
      bdWebUrl: BASE.BD_WEB_URL,
      urlApi: "http://127.0.0.1:8000",
      google: null,
      microsoft: null,
      oauthSimulado: false,
    });
    expect(leerConfiguracionAuth({ ...BASE, GOOGLE_CLIENT_ID: "id", GOOGLE_CLIENT_SECRET: "s" }).google).toEqual({
      clientId: "id",
      clientSecret: "s",
    });
  });

  it("RF-SEG-009.CA1 Google va con sus dos variables o con ninguna", () => {
    expect(() => leerConfiguracionAuth({ ...BASE, GOOGLE_CLIENT_ID: "id" })).toThrow(
      "Las variables GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET van juntas: falta GOOGLE_CLIENT_SECRET",
    );
  });

  it("RF-SEG-009.CA1 falta o es corto el secreto: el error nombra la variable y no su valor", () => {
    expect(() => leerConfiguracionAuth({ ...BASE, BETTER_AUTH_SECRET: "" })).toThrow("Falta la variable de entorno BETTER_AUTH_SECRET");
    const corto = "corto-de-31-caracteres-00000000";
    expect(() => leerConfiguracionAuth({ ...BASE, BETTER_AUTH_SECRET: corto })).toThrow(
      "La variable de entorno BETTER_AUTH_SECRET debe tener al menos 32 caracteres",
    );
    try {
      leerConfiguracionAuth({ ...BASE, BETTER_AUTH_SECRET: corto });
    } catch (error) {
      expect(String(error)).not.toContain(corto);
    }
    for (const nombre of ["BETTER_AUTH_URL", "BD_WEB_URL", "API_URL", "ABASTO_AMBIENTE"]) {
      expect(() => leerConfiguracionAuth({ ...BASE, [nombre]: undefined })).toThrow(`Falta la variable de entorno ${nombre}`);
    }
  });

  it("RF-SEG-010.CA2 en pruebas y producción la web es https y la cookie lleva Secure y __Secure-", () => {
    expect(() => leerConfiguracionAuth({ ...BASE, ABASTO_AMBIENTE: "pruebas" })).toThrow(
      "La variable de entorno BETTER_AUTH_URL debe usar https en pruebas y producción",
    );
    expect([cookiesSeguras("local"), cookiesSeguras("ci"), cookiesSeguras("pruebas"), cookiesSeguras("produccion")]).toEqual([
      false, false, true, true,
    ]);
  });
});
