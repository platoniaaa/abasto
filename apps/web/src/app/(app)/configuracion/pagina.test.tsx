import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
const sesion = vi.hoisted(() => ({ segundaClave: false }));
vi.mock("../../../lib/auth/sesion", () => ({ sesionActual: async () => ({ correo: "ana@ejemplo.cl", segundaClave: sesion.segundaClave }) }));
const permiso = vi.hoisted(() => ({ gestiona: true }));
vi.mock("../../../lib/rol", () => ({ puedo: async (accion: string) => permiso.gestiona && (accion.startsWith("usuarios") || accion.startsWith("sucursales") || accion === "empresa.editar") }));
vi.mock("../../../lib/buzon_local", () => ({ enlaceDeInvitacionLocal: async () => null }));
vi.mock("../abastin/PasoWhatsapp", () => ({ PasoWhatsapp: () => null }));
vi.mock("./EncargadoCompras", () => ({ EncargadoCompras: () => null }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));
vi.mock("../arranque/acciones", () => ({ afinar: vi.fn() }));
const arranque = vi.hoisted(() => ({ datos: null as null | { estado: string; respuestas: Record<string, Record<string, string | number>> } }));

import Configuracion, { metadata } from "./page";

const EMPRESA = { revision: 1, nombre_fantasia: "Ferretería Demo", razon_social: null, rut: null, rubro: null };
const SUCURSALES = {
  datos: [
    { id: "s1", revision: 2, codigo: "centro", nombre: "Centro", activa: true, vende_al_publico: true, rol: "sucursal", region_codigo: null },
    { id: "s2", revision: 1, codigo: "bodega", nombre: "Bodega", activa: true, vende_al_publico: false, rol: "bodega_central", region_codigo: "CL-BI" },
    { id: "s3", revision: 4, codigo: "norte", nombre: "Norte", activa: false, vende_al_publico: true, rol: "sucursal", region_codigo: null },
  ],
  uso_sucursales: 2,
  limite_sucursales: 3,
};
const persona = (id: string, nombre: string, correo: string, rol: string, estado = "activa") => ({
  id,
  revision: 3,
  usuario: { id: `u-${id}`, nombre, correo, ultimo_acceso_en: null },
  rol,
  estado,
  sucursal_ids: [],
});
const MEMBRESIAS = {
  datos: [
    persona("m1", "Ana", "ana@ejemplo.cl", "administrador"),
    persona("m2", "Beto", "beto@ejemplo.cl", "comprador"),
    persona("m3", "Carla", "carla@ejemplo.cl", "comprador", "desactivada"),
    persona("m4", "Fede", "fede@ejemplo.cl", "administrador", "desactivada"),
  ],
};
const INVITACIONES = {
  datos: [
    {
      id: "i1",
      revision: 1,
      correo: "dani@ejemplo.cl",
      rol: "encargado_sucursal",
      sucursal_ids: ["s1", "s2"],
      estado: "pendiente",
      vence_en: "2026-12-04T15:00:00Z",
      invitada_por: { nombre: "Ana" },
      correo_estado: "fallido",
    },
    { id: "i2", revision: 1, correo: "eva@ejemplo.cl", rol: "comprador", estado: "aceptada", vence_en: "2026-12-04T15:00:00Z", invitada_por: null, correo_estado: "enviado" },
  ],
};

async function pagina(): Promise<string> {
  llamarApi.mockImplementation(async (ruta?: string) => {
    if (typeof ruta !== "string") return { ok: false, error: { mensaje: "x" } };
    const datos = ruta.endsWith("/empresa") ? EMPRESA : ruta.endsWith("/sucursales") ? SUCURSALES : ruta.endsWith("/membresias") ? MEMBRESIAS : ruta.startsWith("/api/v1/invitaciones") ? INVITACIONES : ruta === "/api/v1/onboarding" ? arranque.datos : null;
    if (datos === null) return { ok: false, error: { mensaje: "x" } };
    return { ok: true, datos };
  });
  return renderToStaticMarkup(await Configuracion({ searchParams: Promise.resolve({}) }));
}

describe("/configuracion: gestión del equipo y las sucursales", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    permiso.gestiona = true;
    sesion.segundaClave = false;
    arranque.datos = null;
  });

  it("ofrece quitar a los demás, nunca a uno mismo, y devolver el acceso a quien no lo tiene", async () => {
    const html = await pagina();
    expect(html.match(/Quitar de la empresa/g)).toHaveLength(1); // solo Beto: Ana es la sesión y Carla ya no tiene acceso
    expect(html).toContain("Confirmo que Beto deja de entrar a esta empresa.");
    expect(html).toContain("Sin acceso");
    expect(html.match(/Devolver el acceso/g)).toHaveLength(2);
    expect(html).not.toMatch(/Borrar|Eliminar usuario/);
  });

  it("RF-PLAT-034.CA4 · devolver el acceso a un Administrador pide la contraseña, o el código si tiene segunda clave", async () => {
    let html = await pagina();
    // Solo el formulario de Fede (Administrador) la pide; el de Carla (Compradora) no. El otro es el de invitar (#5).
    expect(html.match(/name="contrasena"/g)).toHaveLength(2);
    expect(html).toContain('id="invitar-clave"');
    expect(html).toContain('id="devolver-m4-clave"');
    expect(html).not.toContain("devolver-m3");
    sesion.segundaClave = true;
    html = await pagina();
    expect(html).not.toContain('name="contrasena"');
    expect(html.match(/name="codigo_2fa"/g)).toHaveLength(2);
  });

  it("RF-PLAT-020.CA1 · cada sucursal muestra su rol, región y si vende al público; CA6 · la región se edita", async () => {
    const html = await pagina();
    expect(html).toContain("Sucursal, Sin región, vende al público");
    expect(html).toContain("Bodega central, Biobío, no vende al público");
    expect(html.match(/name="region_codigo"/g)).toHaveLength(3);
    expect(html.match(/<option value="CL-[A-Z]+"/g)).toHaveLength(16 * 3);
    expect(html).toMatch(/<option value="CL-BI" selected="">Biobío<\/option>/);
  });

  it("muestra las invitaciones pendientes con quién invitó, vencimiento, estado del correo, reenviar y cancelar", async () => {
    const html = await pagina();
    expect(html).toContain("dani@ejemplo.cl");
    expect(html).toContain("Invitó Ana");
    expect(html).toContain("Vence el 04-12-2026");
    expect(html).toContain("No se pudo enviar el correo");
    expect(html).toContain("Reenviar");
    expect(html).toContain("Cancelar invitación");
    expect(html).toContain("Encargado de sucursal en Centro, Bodega.");
    expect(html).not.toContain("eva@ejemplo.cl"); // la aceptada ya es parte del equipo
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/invitaciones?estado=pendiente"); // la página de la API no las deja fuera
  });

  it("cada casilla de confirmación viaja con el formulario para que la acción la vuelva a revisar", async () => {
    const html = await pagina();
    // Quitar a Beto, cancelar la invitación y desactivar dos sucursales.
    const casillas = html.match(/<input[^>]*name="confirmo"[^>]*>/g) ?? [];
    expect(casillas).toHaveLength(4);
    for (const casilla of casillas) expect(casilla).toMatch(/required=""/);
  });

  it("sin permiso de gestión solo se ve la información, sin acciones", async () => {
    permiso.gestiona = false;
    const html = await pagina();
    expect(html).toContain("dani@ejemplo.cl");
    expect(html).not.toMatch(/Quitar de la empresa|Devolver el acceso|Reenviar|Cancelar invitación|>Editar<|Desactivar sucursal/);
  });

  it("permite editar cada sucursal, desactivar las activas con confirmación y activar las inactivas", async () => {
    const html = await pagina();
    expect(html.match(/>Editar</g)).toHaveLength(3);
    expect(html.match(/Desactivar sucursal/g)).toHaveLength(2);
    expect(html).toContain("Activar sucursal");
    expect(html).toContain("Sus datos quedan guardados.");
    expect(html).toContain("Sin bodega central, la lógica de red se apaga desde el próximo cálculo.");
  });
});

describe("/configuracion: afinar las sugerencias", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    permiso.gestiona = true;
    arranque.datos = { estado: "completado", respuestas: { OB15: { nivel_servicio: "0.98" }, OB08: { tipo_stock: "disponible" }, OB05: { sistema_ventas: "otro", sistema_ventas_detalle: "Cuaderno" } } };
  });

  it("el título de la pestaña es «Configuración» y ya no manda a la configuración inicial de 15 preguntas", async () => {
    const html = await pagina();
    expect(metadata.title).toBe("Configuración");
    expect(html).not.toContain('href="/arranque"');
    expect(html).not.toContain(" · ");
  });

  it("deja responder las preguntas del arranque cuando quiera, con lo ya respondido a la vista", async () => {
    const html = await pagina();
    expect(html).toContain('href="#afinar"');
    expect(html).toContain('id="afinar"');
    expect(html).toContain("Afinar las sugerencias");
    expect(html).toContain("Casi nunca (98%)"); // OB15 respondida en la bienvenida
    expect(html).toContain("Disponible"); // OB08
    expect(html).toContain("Otro (Cuaderno)"); // OB05 desde el alta, con su detalle
    expect(html).toContain("Lo dejamos sin definir."); // OB14 sin responder: el valor por defecto
    expect(html).not.toContain("Nombre, RUT y rubro"); // OB01 ya está en «Datos de la empresa»
    expect(html).not.toContain("Cuánto se demoran en llegar"); // las de proveedores van en su ficha
    expect(html).toContain('href="/proveedores"');
  });

  it("sin permiso para cambiar la empresa se ven las respuestas, sin formularios", async () => {
    permiso.gestiona = false;
    const html = await pagina();
    expect(html).toContain("Solo quien administra la empresa puede cambiar esta respuesta.");
    expect(html).not.toContain('name="nivel_servicio"');
  });

  it("si el arranque no responde, la sección no aparece y el resto de la página sí", async () => {
    arranque.datos = null;
    const html = await pagina();
    expect(html).not.toContain('id="afinar"');
    expect(html).toContain("Datos de la empresa");
  });

  it("el Administrador ve el formato de órdenes para tu sistema, aparte de las integraciones de ventas", async () => {
    const html = await pagina();
    expect(html).toContain('href="/configuracion/formato-oc"');
    expect(html).toContain("Formato de órdenes para tu sistema");
    expect(html).toContain("Cómo salen las columnas, fechas y decimales cuando descargas tus OC.");
    permiso.gestiona = false;
    expect(await pagina()).not.toContain('href="/configuracion/formato-oc"');
  });
});
