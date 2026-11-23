import { Client } from "pg";
import { describe, expect, it } from "vitest";

import { conexionConCa } from "./ssl_bd";

const URL_BD = "postgresql://abasto_auth.ref:clave@aws-0-us-east-1.pooler.supabase.com:5432/postgres?sslmode=verify-full";
const PEM = "-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----";

describe("conexionConCa", () => {
  it("sin BD_WEB_CA deja la URL igual", () => {
    expect(conexionConCa(URL_BD, undefined)).toEqual({ connectionString: URL_BD });
    expect(conexionConCa(URL_BD, "  ")).toEqual({ connectionString: URL_BD });
  });

  it("con BD_WEB_CA exige el certificado y node-postgres lo usa", () => {
    const opciones = conexionConCa(URL_BD, PEM.replace(/\n/g, "\\n"));
    expect(opciones.connectionString).not.toContain("sslmode");
    expect(opciones.ssl).toEqual({ ca: PEM, rejectUnauthorized: true });
    const cliente = new Client(opciones) as unknown as { connectionParameters: { ssl: unknown; user: string; host: string } };
    expect(cliente.connectionParameters.ssl).toEqual({ ca: PEM, rejectUnauthorized: true });
    expect(cliente.connectionParameters.user).toBe("abasto_auth.ref");
    expect(cliente.connectionParameters.host).toBe("aws-0-us-east-1.pooler.supabase.com");
  });

  it("rechaza un valor que no es un certificado", () => {
    expect(() => conexionConCa(URL_BD, "no-es-pem")).toThrow("BD_WEB_CA");
  });
});
