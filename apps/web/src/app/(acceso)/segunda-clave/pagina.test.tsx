// La segunda clave es voluntaria desde el 28-11-2026: se activa desde /perfil, se vuelve ahí con el aviso, trae el QR además de la clave
// escrita y quien entró con Google sin contraseña recibe el camino para crearla en vez de un error.
import { renderToStaticMarkup } from "react-dom/server";
import type { ReactElement } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ segundaClave: false, conContrasena: true, llamarAuth: vi.fn() }));
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT:${ruta}`);
  },
}));
vi.mock("next/headers", () => ({ headers: async () => new Headers(), cookies: async () => ({ set: vi.fn() }) }));
vi.mock("../../../lib/auth/sesion", () => ({
  sesionActual: async () => ({ authUserId: "u1", correo: "ana@ejemplo.cl", esSuperAdmin: false, segundaClave: m.segundaClave }),
}));
vi.mock("../../../lib/auth/cuenta_propia", () => ({ tieneContrasena: async () => m.conContrasena }));
vi.mock("../../../lib/auth/servidor", () => ({ obtenerAuth: () => ({ config: { ambiente: "local", oauthSimulado: true } }) }));
vi.mock("../../../lib/auth/manejador", () => ({ llamarAuth: (...a: unknown[]) => m.llamarAuth(...a), copiarCookies: vi.fn() }));

import { confirmarActivacion, iniciarActivacion } from "./acciones";
import { destinoTrasActivar } from "./destino";
import SegundaClave from "./page";

const pagina = async (busqueda: Record<string, string> = {}) =>
  renderToStaticMarkup((await SegundaClave({ searchParams: Promise.resolve(busqueda) })) as ReactElement);
const datos = (campos: Record<string, string>) => {
  const d = new FormData();
  for (const [k, v] of Object.entries(campos)) d.set(k, v);
  return d;
};

beforeEach(() => {
  m.segundaClave = false;
  m.conContrasena = true;
  m.llamarAuth.mockReset();
  vi.unstubAllEnvs();
});

describe("/segunda-clave voluntaria", () => {
  it("dice que es opcional y no que sea obligatoria", async () => {
    vi.stubEnv("ABASTO_2FA_OBLIGATORIA", "no");
    const html = await pagina({ motivo: "duenos" });
    expect(html).toContain("Es opcional.");
    expect(html).not.toContain("necesitan una segunda clave");
    expect(html).toContain('href="/perfil"');
  });

  it("si se vuelve a exigir, explica por qué", async () => {
    vi.stubEnv("ABASTO_2FA_OBLIGATORIA", "si");
    expect(await pagina({ motivo: "duenos" })).toContain("Los Administradores de una empresa necesitan una segunda clave para seguir.");
  });

  it("quien entró con Google sin contraseña recibe el enlace para crearla", async () => {
    m.conContrasena = false;
    const html = await pagina();
    expect(html).toContain("todavía no tiene contraseña");
    expect(html).toContain('href="/recuperar?crear=1"');
    expect(html).not.toContain('name="clave"');
  });

  it("ya activa, vuelve al perfil", async () => {
    m.segundaClave = true;
    await expect(pagina()).rejects.toThrow("REDIRECT:/perfil");
  });
});

describe("la activación", () => {
  const uri = "otpauth://totp/Abasto:ana%40ejemplo.cl?secret=JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP&issuer=Abasto";

  it("trae el QR dibujado en el servidor y la clave escrita", async () => {
    m.llamarAuth.mockResolvedValue(Response.json({ totpURI: uri, backupCodes: ["aaaa-bbbb"] }));
    const estado = await iniciarActivacion({ paso: "contrasena" }, datos({ clave: "secreta" }));
    expect(estado.paso).toBe("codigo");
    if (estado.paso !== "codigo") return;
    expect(estado.secreto).toBe("JBSW Y3DP EHPK 3PXP JBSW Y3DP EHPK 3PXP");
    expect(estado.qr?.vista).toMatch(/^0 0 \d+ \d+$/);
    expect(estado.qr?.trazo).toMatch(/^M\d/);
  });

  it("al terminar por su cuenta vuelve a /perfil con el aviso", async () => {
    m.llamarAuth.mockResolvedValue(Response.json({}));
    const previo = { paso: "codigo" as const, uri, secreto: "x", qr: null, respaldo: [] };
    await expect(confirmarActivacion(previo, datos({ codigo: "123 456" }))).rejects.toThrow("REDIRECT:/perfil?segunda_clave=activa");
  });

  it("cuando era obligatoria sigue a lo que iba a abrir", () => {
    expect(destinoTrasActivar("duenos")).toBe("/inicio?segunda_clave=activa");
    expect(destinoTrasActivar("plataforma")).toBe("/plataforma");
    expect(destinoTrasActivar("")).toBe("/perfil?segunda_clave=activa");
  });
});
