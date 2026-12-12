import { beforeEach, describe, expect, test, vi } from "vitest";

const m = vi.hoisted(() => ({ llamarApi: vi.fn(), confirmar: vi.fn() }));

vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT ${decodeURIComponent(ruta)}`);
  },
}));
vi.mock("../../../lib/api", () => ({ llamarApi: m.llamarApi }));
vi.mock("../../../lib/auth/confirmar", () => ({ confirmarIdentidad: m.confirmar }));

import { cambiarEstadoSucursal, cancelarInvitacion, devolverAcceso, editarSucursal, quitarPersona, reenviarInvitacion } from "./acciones_equipo";

function formulario(valores: Record<string, string> = {}): FormData {
  const datos = new FormData();
  for (const [nombre, valor] of Object.entries(valores)) datos.set(nombre, valor);
  return datos;
}
const CONFIRMADO = () => formulario({ confirmo: "si" });
const CON_CLAVE = { metodo: "POST", revision: 3, idempotencia: expect.any(String) };

beforeEach(() => {
  vi.resetAllMocks();
  m.llamarApi.mockResolvedValue({ ok: true, datos: {} });
  m.confirmar.mockResolvedValue(null);
});

describe("quitar a una persona de la empresa (RF-PLAT-034)", () => {
  test("CA1 · desactiva la membresía con su revisión y clave de idempotencia, y avisa que su historial se conserva", async () => {
    await expect(quitarPersona("m2", 3, "Beto", CONFIRMADO())).rejects.toThrow(
      "REDIRECT /configuracion?ok=Beto ya no tiene acceso a la empresa. Lo que hizo sigue con su nombre.",
    );
    expect(m.llamarApi).toHaveBeenCalledWith("/api/v1/membresias/m2/desactivar", CON_CLAVE);
  });

  test("sin la casilla marcada no llama a la API", async () => {
    await expect(quitarPersona("m2", 3, "Beto", formulario())).rejects.toThrow("REDIRECT /configuracion?error=Marca la casilla para confirmar.");
    expect(m.llamarApi).not.toHaveBeenCalled();
  });

  test("CA3 · el rechazo por último Administrador se muestra tal cual", async () => {
    m.llamarApi.mockResolvedValue({ ok: false, error: { codigo: "ULTIMO_ADMINISTRADOR", mensaje: "Tu empresa necesita al menos un Administrador activo." } });
    await expect(quitarPersona("m1", 3, "Ana", CONFIRMADO())).rejects.toThrow("?error=Tu empresa necesita al menos un Administrador activo.");
  });

  test("CA4 · devolver el acceso confirma la identidad y usa activar con revisión e idempotencia", async () => {
    const datos = formulario({ contrasena: "clave-de-prueba" });
    await expect(devolverAcceso("m3", 3, "Carla", datos)).rejects.toThrow("?ok=Carla volvió a tener acceso a la empresa.");
    expect(m.confirmar).toHaveBeenCalledWith(datos);
    expect(m.llamarApi).toHaveBeenCalledWith("/api/v1/membresias/m3/activar", CON_CLAVE);
    expect(m.confirmar.mock.invocationCallOrder[0]).toBeLessThan(m.llamarApi.mock.invocationCallOrder[0]!);
  });

  test("reenviar la invitación de un Administrador confirma antes que eres tú (revisión 12-12-2026 #5)", async () => {
    m.confirmar.mockResolvedValue("La contraseña no es correcta.");
    await expect(reenviarInvitacion("i1", 3, "dani@ejemplo.cl", formulario({ contrasena: "mala" }))).rejects.toThrow("?error=La contraseña no es correcta.");
    expect(m.llamarApi).not.toHaveBeenCalled();
  });

  test("CA4 · si la contraseña o el código no sirven, no llama a la API y muestra el motivo", async () => {
    m.confirmar.mockResolvedValue("La contraseña no es correcta.");
    await expect(devolverAcceso("m1", 3, "Ana", formulario({ contrasena: "mala" }))).rejects.toThrow("?error=La contraseña no es correcta.");
    expect(m.llamarApi).not.toHaveBeenCalled();
  });

  test("CA4 · sin reautenticación vigente se muestra el mensaje de la API", async () => {
    m.llamarApi.mockResolvedValue({ ok: false, error: { codigo: "REAUTENTICACION_REQUERIDA", mensaje: "Vuelve a escribir tu contraseña para confirmar esta acción." } });
    await expect(devolverAcceso("m1", 3, "Ana", formulario())).rejects.toThrow("?error=Vuelve a escribir tu contraseña");
  });
});

describe("invitaciones pendientes (RF-PLAT-032)", () => {
  test("CA2 · reenviar avisa que el enlace anterior ya no sirve", async () => {
    await expect(reenviarInvitacion("i1", 3, "dani@ejemplo.cl", formulario())).rejects.toThrow(
      "?ok=Reenvié la invitación a dani@ejemplo.cl. El enlace anterior ya no sirve.",
    );
    expect(m.llamarApi).toHaveBeenCalledWith("/api/v1/invitaciones/i1/reenviar", CON_CLAVE);
  });

  test("CA3 · cancelar pide confirmación y revoca con revisión e idempotencia", async () => {
    await expect(cancelarInvitacion("i1", 3, "dani@ejemplo.cl", formulario())).rejects.toThrow("?error=Marca la casilla");
    expect(m.llamarApi).not.toHaveBeenCalled();
    await expect(cancelarInvitacion("i1", 3, "dani@ejemplo.cl", CONFIRMADO())).rejects.toThrow("liberaste el cupo.");
    expect(m.llamarApi).toHaveBeenCalledWith("/api/v1/invitaciones/i1/revocar", CON_CLAVE);
  });

  test("una revisión vieja muestra el mensaje de la API", async () => {
    m.llamarApi.mockResolvedValue({ ok: false, error: { codigo: "REVISION_DESACTUALIZADA", mensaje: "Alguien cambió esto." } });
    await expect(reenviarInvitacion("i1", 1, "dani@ejemplo.cl", formulario())).rejects.toThrow("?error=Alguien cambió esto.");
  });
});

describe("editar sucursales (RF-PLAT-021 y RF-PLAT-022)", () => {
  test("guarda nombre y si vende al público, nunca el código", async () => {
    await expect(editarSucursal("s1", 2, formulario({ nombre: "  Centro Sur ", vende_al_publico: "si" }))).rejects.toThrow("?ok=Guardé");
    expect(m.llamarApi).toHaveBeenCalledWith("/api/v1/sucursales/s1", {
      metodo: "PATCH",
      revision: 2,
      cuerpo: { nombre: "Centro Sur", region_codigo: null, vende_al_publico: true },
    });
    await expect(editarSucursal("s1", 2, formulario({ nombre: "Centro" }))).rejects.toThrow("?ok=");
    expect(m.llamarApi).toHaveBeenLastCalledWith("/api/v1/sucursales/s1", {
      metodo: "PATCH",
      revision: 2,
      cuerpo: { nombre: "Centro", region_codigo: null, vende_al_publico: false },
    });
  });

  test("RF-PLAT-020.CA6 · cambia la región; una que no es de Chile no llama a la API", async () => {
    await expect(editarSucursal("s1", 2, formulario({ nombre: "Centro", region_codigo: "CL-BI" }))).rejects.toThrow("?ok=Guardé");
    expect(m.llamarApi).toHaveBeenCalledWith("/api/v1/sucursales/s1", {
      metodo: "PATCH",
      revision: 2,
      cuerpo: { nombre: "Centro", region_codigo: "CL-BI", vende_al_publico: false },
    });
    m.llamarApi.mockClear();
    await expect(editarSucursal("s1", 2, formulario({ nombre: "Centro", region_codigo: "XX-ZZ" }))).rejects.toThrow("?error=Elige una de las regiones");
    await expect(editarSucursal("s1", 2, formulario({ nombre: "Centro", region_codigo: "toString" }))).rejects.toThrow("?error=Elige una de las regiones");
    expect(m.llamarApi).not.toHaveBeenCalled();
  });

  test("un nombre corto no llama a la API", async () => {
    await expect(editarSucursal("s1", 2, formulario({ nombre: "C" }))).rejects.toThrow("entre 2 y 80 caracteres");
    expect(m.llamarApi).not.toHaveBeenCalled();
  });

  test("CA1 · desactivar pide confirmación; CA2 a CA4 · los rechazos de la API se muestran", async () => {
    await expect(cambiarEstadoSucursal("s1", 2, false, formulario())).rejects.toThrow("?error=Marca la casilla");
    expect(m.llamarApi).not.toHaveBeenCalled();
    await expect(cambiarEstadoSucursal("s1", 2, false, CONFIRMADO())).rejects.toThrow("?ok=Desactivé la sucursal. Sus datos quedan guardados.");
    expect(m.llamarApi).toHaveBeenCalledWith("/api/v1/sucursales/s1", { metodo: "PATCH", revision: 2, cuerpo: { activa: false } });
    m.llamarApi.mockResolvedValue({ ok: false, error: { codigo: "SUCURSAL_UNICA", mensaje: "Tu empresa necesita al menos una sucursal activa." } });
    await expect(cambiarEstadoSucursal("s1", 2, false, CONFIRMADO())).rejects.toThrow("?error=Tu empresa necesita al menos una sucursal activa.");
  });

  test("CA6 · activar no pide casilla y el límite del plan lo responde la API", async () => {
    await expect(cambiarEstadoSucursal("s3", 4, true, formulario())).rejects.toThrow("?ok=Activé la sucursal.");
    expect(m.llamarApi).toHaveBeenCalledWith("/api/v1/sucursales/s3", { metodo: "PATCH", revision: 4, cuerpo: { activa: true } });
    m.llamarApi.mockResolvedValue({ ok: false, error: { codigo: "LIMITE_PLAN", mensaje: "Llegaste al límite de sucursales de tu plan." } });
    await expect(cambiarEstadoSucursal("s3", 4, true, formulario())).rejects.toThrow("?error=Llegaste al límite");
  });
});
