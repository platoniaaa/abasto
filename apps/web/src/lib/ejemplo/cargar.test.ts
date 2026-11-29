import { describe, expect, test } from "vitest";

import type { OpcionesLlamada, RespuestaApi } from "../api";
import { cargarPlanilla, ejemploCargado, type LlamarApi, puedeCargarse, situacionDeDatos, TEXTO_SESION, TEXTO_YA_HAY_VENTAS } from "./cargar";
import { generarEjemplo } from "./generar";
import { planillaDeEjemplo } from "./planillas";

type Llamada = { ruta: string; opciones?: OpcionesLlamada };
type Respuesta = { estado?: number; datos?: unknown; error?: string };

const bien = <T,>(datos: T, estado = 200): RespuestaApi<T> => ({ ok: true, estado, datos, cabeceras: new Headers() });
const mal = <T,>(mensaje: string, estado = 422): RespuestaApi<T> => ({ ok: false, estado, error: { codigo: "X", mensaje }, cabeceras: new Headers() });

/** Una API de mentira: responde según la ruta y anota cada llamada. */
function apiFalsa(respuestas: Record<string, Respuesta | ((n: number) => Respuesta)>) {
  const llamadas: Llamada[] = [];
  const veces: Record<string, number> = {};
  const llamar: LlamarApi = async <T,>(ruta: string, opciones?: OpcionesLlamada) => {
    llamadas.push({ ruta, opciones });
    const clave = Object.keys(respuestas).find((k) => ruta.endsWith(k) || ruta.startsWith(k));
    if (!clave) return mal<T>(`sin respuesta para ${ruta}`, 500);
    veces[clave] = (veces[clave] ?? 0) + 1;
    const guardada = respuestas[clave];
    const r = typeof guardada === "function" ? guardada(veces[clave]) : guardada;
    return r.error ? mal<T>(r.error, r.estado) : bien(r.datos as T, r.estado);
  };
  return { llamar, llamadas };
}

const PLANILLA = planillaDeEjemplo(generarEjemplo("ferreteria", "2026-11-29"), "proveedores");
const VENTAS = planillaDeEjemplo(generarEjemplo("ferreteria", "2026-11-29"), "ventas");
const CREADA = { datos: { id: "c1", partes: 1, parte_max_bytes: 1_000_000 }, estado: 201 };
const LISTA = { datos: { estado: "lista", analisis: { lista_para_confirmar: true, total_errores: 0, errores: [] } } };
const CONFIRMADA = { datos: { estado: "confirmada", confirmada: true, resultado: { filas_guardadas: 7, total_errores: 0, errores: [] } } };

describe("cargar una planilla del ejemplo", () => {
  test("sigue el camino de una carga normal: declara el archivo, manda sus bytes, revisa y confirma", async () => {
    const { llamar, llamadas } = apiFalsa({ "/cargas/previas": CREADA, "/analizar": LISTA, "/confirmar": CONFIRMADA });
    const partes: { ruta: string; bytes: number }[] = [];
    const r = await cargarPlanilla(llamar, async (ruta, contenido) => (partes.push({ ruta, bytes: contenido.byteLength }), Response.json({})), PLANILLA);
    expect(r).toEqual({ ok: true, filas: 7 });
    const bytes = new TextEncoder().encode(PLANILLA.contenido).length;
    expect(llamadas[0]).toEqual({
      ruta: "/api/v1/cargas/previas",
      opciones: { metodo: "POST", cuerpo: { tipo: "proveedores", nombre_archivo: "ejemplo-abasto-ferreteria-proveedores.csv", tamano_bytes: bytes } },
    });
    expect(partes).toEqual([{ ruta: "cargas/previas/c1/partes/0", bytes }]);
    expect(llamadas.slice(1).map((l) => l.ruta)).toEqual(["/api/v1/cargas/previas/c1/analizar", "/api/v1/cargas/previas/c1/confirmar"]);
    // Declara que sabe responder las preguntas de la API: así nunca se reemplazan ventas ni se pone una fecha de stock en silencio.
    for (const l of llamadas.slice(1)) expect(l.opciones?.cuerpo).toEqual({ mapeo: {}, fusiones: [], elige_reemplazo: true, elige_fecha_stock: true });
  });

  test("un archivo más grande que una parte se manda en varias, sin perder bytes", async () => {
    const { llamar } = apiFalsa({ "/cargas/previas": { datos: { id: "c1", parte_max_bytes: 50_000 }, estado: 201 }, "/analizar": LISTA, "/confirmar": CONFIRMADA });
    const partes: number[] = [];
    await cargarPlanilla(llamar, async (_, contenido) => (partes.push(contenido.byteLength), Response.json({})), VENTAS);
    const bytes = new TextEncoder().encode(VENTAS.contenido).length;
    expect(partes.length).toBe(Math.ceil(bytes / 50_000));
    expect(partes.reduce((a, b) => a + b, 0)).toBe(bytes);
    expect(Math.max(...partes)).toBeLessThanOrEqual(50_000);
  });

  test.each([
    ["la revisión encuentra errores", { "/analizar": { datos: { estado: "lista", analisis: { lista_para_confirmar: false, total_errores: 1, errores: [{ fila: 4, mensaje: "El proveedor X no existe." }] } } } }, "Fila 4: El proveedor X no existe."],
    ["el archivo no se puede leer", { "/analizar": { datos: { estado: "rechazada", mensaje_error: "No pudimos leer el archivo." } } }, "No pudimos leer el archivo."],
    ["el plan ya usó sus cargas del mes", { "/confirmar": { datos: { estado: "lista", confirmada: false, aviso: "Ya usaste tus 4 cargas de este mes." } } }, "Ya usaste tus 4 cargas de este mes."],
    ["ya hay ventas que la carga borraría", { "/confirmar": { datos: { estado: "lista", confirmada: false, analisis: { lista_para_confirmar: true, total_errores: 0, errores: [], reemplazo_pendiente: true } } } }, TEXTO_YA_HAY_VENTAS],
    ["la confirmación falla en la API", { "/confirmar": { error: "No tienes permiso para cargar proveedores.", estado: 403 } }, "No tienes permiso para cargar proveedores."],
    ["la carga queda corriendo en segundo plano", { "/analizar": { datos: { estado: "analizando" }, estado: 202 } }, "más de lo esperado"],
  ])("si %s, lo dice y descarta la carga: no queda nada a medias esperando", async (_, cambio, mensaje) => {
    const { llamar, llamadas } = apiFalsa({ "/descartar": { estado: 204 }, "/analizar": LISTA, "/confirmar": CONFIRMADA, ...cambio, "/cargas/previas": CREADA });
    const r = await cargarPlanilla(llamar, async () => Response.json({}), PLANILLA);
    expect(r.ok).toBe(false);
    expect(r.ok ? "" : r.mensaje).toContain(mensaje);
    expect(llamadas.at(-1)?.ruta).toBe("/api/v1/cargas/previas/c1/descartar");
  });

  test("si no se puede declarar el archivo, no hay nada que descartar", async () => {
    const { llamar, llamadas } = apiFalsa({ "/cargas/previas": { error: "No tienes permiso.", estado: 403 } });
    expect(await cargarPlanilla(llamar, async () => Response.json({}), PLANILLA)).toEqual({ ok: false, mensaje: "No tienes permiso." });
    expect(llamadas).toHaveLength(1);
  });

  test("si la sesión termina o se corta la subida de una parte, lo explica", async () => {
    const api = () => apiFalsa({ "/descartar": { estado: 204 }, "/cargas/previas": CREADA });
    expect(await cargarPlanilla(api().llamar, async () => null, PLANILLA)).toEqual({ ok: false, mensaje: TEXTO_SESION });
    const cortada = await cargarPlanilla(api().llamar, async () => Response.json({ error: { mensaje: "Cada parte debe traer entre 1 byte y 1 MB." } }, { status: 422 }), PLANILLA);
    expect(cortada).toEqual({ ok: false, mensaje: "Cada parte debe traer entre 1 byte y 1 MB." });
  });
});

const lista = (codigos: string[], total = codigos.length) => ({ datos: { datos: codigos.map((codigo) => ({ codigo })), pagina: { total } } });

describe("saber si la empresa tiene el ejemplo", () => {
  test("lo reconoce por el código de sus productos, con una sola consulta", async () => {
    const { llamar, llamadas } = apiFalsa({ "/api/v1/productos": lista(["EJEMPLO-R001", "EJEMPLO-R002"], 120) });
    expect(await ejemploCargado(llamar)).toEqual({ rubro: "repuestos", productos: 120 });
    expect(llamadas).toEqual([{ ruta: "/api/v1/productos?q=EJEMPLO-&limite=5", opciones: undefined }]);
  });

  test("un producto propio que solo contiene la palabra no cuenta, y sin respuesta de la API no hay franja", async () => {
    expect(await ejemploCargado(apiFalsa({ "/api/v1/productos": lista(["AB-EJEMPLO-1"]) }).llamar)).toBeNull();
    expect(await ejemploCargado(apiFalsa({ "/api/v1/productos": lista([]) }).llamar)).toBeNull();
    expect(await ejemploCargado(apiFalsa({ "/api/v1/productos": { error: "Algo falló.", estado: 500 } }).llamar)).toBeNull();
  });
});

describe("qué hay cargado respecto del ejemplo", () => {
  const resumen = (proveedores: number, productos: number, ventas: number, stock: number) => ({ datos: { proveedores, productos, ventas, stock } });

  test("una empresa sin nada cargado: se le puede ofrecer el ejemplo", async () => {
    const s = await situacionDeDatos(apiFalsa({ "/cargas/resumen": resumen(0, 0, 0, 0) }).llamar);
    expect(s).toEqual({ tipo: "vacia" });
    expect(puedeCargarse(s, "ferreteria")).toEqual({ ok: true });
  });

  test("solo el ejemplo, completo o a medias: se puede terminar el mismo, no otro", async () => {
    const completo = await situacionDeDatos(apiFalsa({ "/cargas/resumen": resumen(7, 120, 6988, 120), "/api/v1/productos": lista(["EJEMPLO-F001"], 120) }).llamar);
    expect(completo).toEqual({ tipo: "ejemplo", rubro: "ferreteria", completo: true });
    const sinStock = await situacionDeDatos(apiFalsa({ "/cargas/resumen": resumen(7, 120, 6988, 0), "/api/v1/productos": lista(["EJEMPLO-F001"], 120) }).llamar);
    expect(sinStock).toEqual({ tipo: "ejemplo", rubro: "ferreteria", completo: false });
    expect(puedeCargarse(sinStock, "ferreteria")).toEqual({ ok: true });
    expect(puedeCargarse(sinStock, "repuestos")).toMatchObject({ ok: false, mensaje: expect.stringContaining("otro rubro") });
  });

  test("si la carga se cortó después de los proveedores, se reconoce por el código de los proveedores", async () => {
    const api = apiFalsa({ "/cargas/resumen": resumen(7, 0, 0, 0), "/api/v1/proveedores": { datos: [{ codigo: "EJEMPLO-RP1" }, { codigo: "EJEMPLO-RP2" }] } });
    expect(await situacionDeDatos(api.llamar)).toEqual({ tipo: "ejemplo", rubro: "repuestos", completo: false });
  });

  test("con datos propios, solos o mezclados con el ejemplo, el ejemplo ya no se carga", async () => {
    const propios = await situacionDeDatos(apiFalsa({ "/cargas/resumen": resumen(3, 40, 900, 40), "/api/v1/productos": lista([]) }).llamar);
    expect(propios).toEqual({ tipo: "propios" });
    const mezcla = await situacionDeDatos(apiFalsa({ "/cargas/resumen": resumen(9, 135, 7000, 135), "/api/v1/productos": lista(["EJEMPLO-F001"], 120) }).llamar);
    expect(mezcla).toEqual({ tipo: "mezcla", rubro: "ferreteria" });
    const soloProveedores = await situacionDeDatos(apiFalsa({ "/cargas/resumen": resumen(2, 0, 0, 0), "/api/v1/proveedores": { datos: [{ codigo: "P-01" }, { codigo: "P-02" }] } }).llamar);
    expect(soloProveedores).toEqual({ tipo: "propios" });
    for (const s of [propios, mezcla, soloProveedores]) expect(puedeCargarse(s, "ferreteria")).toMatchObject({ ok: false, mensaje: expect.stringContaining("datos propios") });
  });

  test("si la API no responde, no se ofrece nada y se dice por qué", async () => {
    const s = await situacionDeDatos(apiFalsa({ "/cargas/resumen": { error: "Abasto no responde en este momento.", estado: 503 } }).llamar);
    expect(s).toEqual({ tipo: "sin_respuesta", mensaje: "Abasto no responde en este momento." });
    expect(puedeCargarse(s, "ferreteria")).toEqual({ ok: false, mensaje: "Abasto no responde en este momento." });
  });
});
