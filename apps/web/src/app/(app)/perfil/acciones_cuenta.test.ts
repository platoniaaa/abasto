import { beforeEach, describe, expect, test, vi } from "vitest";

const m = vi.hoisted(() => ({
  llamarApi: vi.fn(),
  reautenticar: vi.fn(),
  verificarCodigo: vi.fn(),
  sesion: vi.fn(),
  tieneContrasena: vi.fn(),
  cambiarPropia: vi.fn(),
  borrarCookie: vi.fn(),
}));

vi.mock("next/cache", () => ({ revalidatePath: vi.fn() }));
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT ${ruta}`);
  },
}));
vi.mock("../../../lib/api", () => ({ llamarApi: m.llamarApi }));
vi.mock("../../../lib/auth/acciones", () => ({ reautenticar: m.reautenticar }));
vi.mock("../../../lib/auth/codigo_sesion", () => ({ verificarCodigoDeLaSesion: m.verificarCodigo }));
vi.mock("../../../lib/auth/sesion", () => ({ sesionActual: m.sesion }));
vi.mock("../../../lib/auth/cuenta_propia", () => ({
  tieneContrasena: m.tieneContrasena,
  cambiarContrasenaPropia: m.cambiarPropia,
  borrarCookieDeSesion: m.borrarCookie,
  TEXTO_ESPERAR: "Espera 15 minutos.",
}));

import { cambiarContrasena, cambiarNombre, eliminarCuenta } from "./acciones_cuenta";

function formulario(valores: Record<string, string>): FormData {
  const datos = new FormData();
  for (const [nombre, valor] of Object.entries(valores)) datos.set(nombre, valor);
  return datos;
}

beforeEach(() => {
  vi.resetAllMocks();
  m.sesion.mockResolvedValue({ authUserId: "u1", segundaClave: false });
  m.tieneContrasena.mockResolvedValue(true);
  m.reautenticar.mockResolvedValue({ ok: true, reautenticadoEn: new Date() });
  m.llamarApi.mockResolvedValue({ ok: true, datos: {} });
});

describe("cambiar el nombre", () => {
  test("RF-PLAT-006.CA2 · usa PATCH con la revisión y sin espacios sobrantes", async () => {
    expect(await cambiarNombre({}, formulario({ nombre: "  Ana Prueba ", revision: "3" }))).toMatchObject({ exito: "Guardamos tu nombre." });
    expect(m.llamarApi).toHaveBeenCalledWith("/api/v1/usuarios/yo", { metodo: "PATCH", cuerpo: { nombre: "Ana Prueba" }, revision: 3 });
  });

  test("un nombre corto no llama a la API y un error de la API se muestra", async () => {
    expect((await cambiarNombre({}, formulario({ nombre: "A", revision: "1" }))).error).toContain("entre 2 y 80");
    expect(m.llamarApi).not.toHaveBeenCalled();
    m.llamarApi.mockResolvedValue({ ok: false, error: { codigo: "REVISION_DESACTUALIZADA", mensaje: "Alguien cambió esto" } });
    expect(await cambiarNombre({}, formulario({ nombre: "Ana", revision: "1" }))).toEqual({ error: "Alguien cambió esto", nombre: "Ana" });
  });
});

describe("cambiar la contraseña", () => {
  const datos = { contrasena_actual: "actual-sintetica", contrasena_nueva: "nueva-sintetica-1", contrasena_repetida: "nueva-sintetica-1" };

  test("valida antes de llamar y no devuelve nunca lo escrito", async () => {
    expect((await cambiarContrasena({}, formulario({ ...datos, contrasena_actual: "" }))).error).toBe("Escribe tu contraseña actual.");
    expect((await cambiarContrasena({}, formulario({ ...datos, contrasena_repetida: "otra" }))).error).toContain("no coinciden");
    expect(m.cambiarPropia).not.toHaveBeenCalled();
    m.cambiarPropia.mockResolvedValue({ ok: false, error: "Tu contraseña actual no es correcta." });
    expect(await cambiarContrasena({}, formulario(datos))).toEqual({ error: "Tu contraseña actual no es correcta." });
  });

  test("con la segunda clave manda a entrar de nuevo; sin ella se queda en el perfil", async () => {
    m.cambiarPropia.mockResolvedValue({ ok: true, entrarDeNuevo: true });
    await expect(cambiarContrasena({}, formulario(datos))).rejects.toThrow("REDIRECT /entrar?restablecida=1");
    m.cambiarPropia.mockResolvedValue({ ok: true, entrarDeNuevo: false });
    expect((await cambiarContrasena({}, formulario(datos))).exito).toContain("Cambiamos tu contraseña");
  });
});

describe("eliminar la cuenta", () => {
  const datos = { confirmacion: "eliminar", contrasena_baja: "actual-sintetica" };

  test("RF-PLAT-008.CA1 · reautentica, llama con clave de idempotencia y cierra la sesión del navegador", async () => {
    await expect(eliminarCuenta({}, formulario(datos))).rejects.toThrow("REDIRECT /entrar?cuenta=eliminada");
    expect(m.reautenticar).toHaveBeenCalledWith("actual-sintetica");
    expect(m.llamarApi).toHaveBeenCalledWith("/api/v1/usuarios/yo/eliminar", { metodo: "POST", idempotencia: expect.stringMatching(/^[0-9a-f-]{36}$/) });
    expect(m.borrarCookie).toHaveBeenCalledOnce();
  });

  test("sin la confirmación o con la contraseña mala no llama a la API", async () => {
    expect((await eliminarCuenta({}, formulario({ ...datos, confirmacion: "" }))).error).toContain("ELIMINAR");
    expect((await eliminarCuenta({}, formulario({ ...datos, contrasena_baja: "" }))).error).toBe("Escribe tu contraseña.");
    m.reautenticar.mockResolvedValue({ ok: false, motivo: "contrasena_incorrecta" });
    const mala = (await eliminarCuenta({}, formulario(datos))).error;
    expect(mala).toBe("Tu contraseña no es correcta. Espera 15 minutos.");
    m.reautenticar.mockResolvedValue({ ok: false, motivo: "bloqueada" });
    expect((await eliminarCuenta({}, formulario(datos))).error).toBe(mala); // 14.8: igual esté o no bloqueada
    m.sesion.mockResolvedValue(null);
    expect((await eliminarCuenta({}, formulario(datos))).error).toContain("Vuelve a entrar");
    expect(m.llamarApi).not.toHaveBeenCalled();
  });

  test("con la segunda clave pide el código y no acepta la contraseña", async () => {
    m.sesion.mockResolvedValue({ authUserId: "u1", segundaClave: true });
    m.verificarCodigo.mockResolvedValue(null);
    expect((await eliminarCuenta({}, formulario(datos))).error).toContain("código");
    m.verificarCodigo.mockResolvedValue({ ok: false, error: "El código no es correcto" });
    expect((await eliminarCuenta({}, formulario({ ...datos, codigo: "000000" }))).error).toBe("El código no es correcto");
    expect(m.reautenticar).not.toHaveBeenCalled();
    expect(m.llamarApi).not.toHaveBeenCalled();
    m.verificarCodigo.mockResolvedValue({ ok: true });
    await expect(eliminarCuenta({}, formulario({ ...datos, codigo: "123456" }))).rejects.toThrow("cuenta=eliminada");
  });

  test("solo con Google decide la API; si pide reautenticación, dice cómo seguir", async () => {
    m.tieneContrasena.mockResolvedValue(false);
    m.llamarApi.mockResolvedValue({ ok: false, error: { codigo: "REAUTENTICACION_REQUERIDA", mensaje: "x", detalle: { metodo: "contrasena" } } });
    expect((await eliminarCuenta({}, formulario(datos))).error).toContain("vuelve a entrar");
    expect(m.reautenticar).not.toHaveBeenCalled();
  });

  test("RF-PLAT-008.CA2 · el único Administrador ve el motivo y conserva su sesión", async () => {
    m.llamarApi.mockResolvedValue({ ok: false, error: { codigo: "ULTIMO_ADMINISTRADOR", mensaje: "Antes de eliminar tu cuenta, nombra a otro Administrador" } });
    expect((await eliminarCuenta({}, formulario(datos))).error).toContain("nombra a otro Administrador");
    expect(m.borrarCookie).not.toHaveBeenCalled();
  });
});
