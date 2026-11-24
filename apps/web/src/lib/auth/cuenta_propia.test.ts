import { beforeEach, expect, test, vi } from "vitest";

const m = vi.hoisted(() => ({ llamarAuth: vi.fn(), copiarCookies: vi.fn(), sesion: vi.fn(), query: vi.fn() }));
vi.mock("next/headers", () => ({ headers: async () => new Headers({ cookie: "sesion=vieja" }), cookies: async () => ({}) }));
vi.mock("../entrada", () => ({ cookieDe: () => "sesion=nueva" }));
vi.mock("./manejador", () => ({ llamarAuth: m.llamarAuth, copiarCookies: m.copiarCookies }));
vi.mock("./servidor", () => ({ obtenerAuth: () => ({ dependencias: { pool: { query: m.query } } }) }));
vi.mock("./sesion", () => ({ sesionActual: m.sesion }));

import { cambiarContrasenaPropia, tieneContrasena } from "./cuenta_propia";

const rutas = () => m.llamarAuth.mock.calls.map(([ruta]) => ruta as string);
const falla = (estado: number, error: unknown) => Response.json({ error }, { status: estado });

beforeEach(() => {
  vi.resetAllMocks();
  m.sesion.mockResolvedValue({ authUserId: "u1", segundaClave: false, empresaActivaId: "empresa-1" });
  m.llamarAuth.mockImplementation(async () => Response.json({}));
});

test("RF-PLAT-006.CA3 · al cambiarla vuelve a fijar la empresa activa en la sesión nueva", async () => {
  expect(await cambiarContrasenaPropia("actual", "nueva")).toEqual({ ok: true, entrarDeNuevo: false });
  expect(rutas()).toEqual(["/change-password", "/organization/set-active"]);
  expect(m.llamarAuth.mock.calls[0][1].cuerpo).toEqual({ currentPassword: "actual", newPassword: "nueva" });
  const activar = m.llamarAuth.mock.calls[1][1];
  expect(activar.cuerpo).toEqual({ organizationId: "empresa-1" });
  expect(activar.cabeceras.get("cookie")).toBe("sesion=nueva");
});

test("con la segunda clave, o si no se pudo fijar la empresa, cierra la sesión nueva y pide entrar de nuevo", async () => {
  m.sesion.mockResolvedValue({ authUserId: "u1", segundaClave: true, empresaActivaId: "empresa-1" });
  expect(await cambiarContrasenaPropia("actual", "nueva")).toEqual({ ok: true, entrarDeNuevo: true });
  expect(rutas()).toEqual(["/change-password", "/sign-out"]);
  m.llamarAuth.mockClear();
  m.sesion.mockResolvedValue({ authUserId: "u1", segundaClave: false, empresaActivaId: "empresa-1" });
  m.llamarAuth.mockImplementation(async (ruta: string) => (ruta === "/organization/set-active" ? falla(500, {}) : Response.json({})));
  expect(await cambiarContrasenaPropia("actual", "nueva")).toEqual({ ok: true, entrarDeNuevo: true });
  expect(rutas()).toEqual(["/change-password", "/organization/set-active", "/sign-out"]);
});

test("RF-PLAT-006.CA4 · los errores salen en español y no tocan las cookies", async () => {
  m.llamarAuth.mockResolvedValueOnce(falla(422, { codigo: "VALIDACION", mensaje: "Revisa los datos marcados.", campos: [] }));
  expect(await cambiarContrasenaPropia("mala", "nueva")).toEqual({ ok: false, error: "Tu contraseña actual no es correcta." });
  m.llamarAuth.mockResolvedValueOnce(falla(422, { campos: [{ mensaje: "Tu contraseña debe tener al menos 10 caracteres." }] }));
  expect(await cambiarContrasenaPropia("actual", "x")).toEqual({ ok: false, error: "Tu contraseña debe tener al menos 10 caracteres." });
  m.llamarAuth.mockResolvedValueOnce(falla(429, { mensaje: "Espera 60 segundos." }));
  expect(await cambiarContrasenaPropia("actual", "nueva")).toEqual({ ok: false, error: "Espera 60 segundos." });
  m.sesion.mockResolvedValueOnce(null);
  expect(await cambiarContrasenaPropia("actual", "nueva")).toMatchObject({ ok: false });
  expect(m.copiarCookies).not.toHaveBeenCalled();
});

test("una cuenta solo con Google no tiene contraseña", async () => {
  m.query.mockResolvedValueOnce({ rows: [] });
  expect(await tieneContrasena("u1")).toBe(false);
  m.query.mockResolvedValueOnce({ rows: [{}] });
  expect(await tieneContrasena("u1")).toBe(true);
});
