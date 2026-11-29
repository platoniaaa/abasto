// Sube una planilla del ejemplo por el mismo camino que una carga hecha a mano (declarar el archivo, mandar sus partes,
// revisar y confirmar) y dice si la empresa tiene el ejemplo cargado. La API llega por parámetro: así se prueba sin red y
// el mismo código sirve en una acción de servidor.
import type { OpcionesLlamada, RespuestaApi } from "../api";
import { esCodigoDeEjemplo, PREFIJO_EJEMPLO, rubroDeCodigo, type RubroEjemplo } from "./marca";
import type { PlanillaLista } from "./planillas";

export type LlamarApi = <T>(ruta: string, opciones?: OpcionesLlamada) => Promise<RespuestaApi<T>>;
/** Manda una parte del archivo (los bytes tal cual). `null`: la sesión terminó. */
export type SubirParte = (ruta: string, contenido: ArrayBuffer) => Promise<Response | null>;

export type ResultadoCarga = { ok: true; filas: number } | { ok: false; mensaje: string };

export type Resumen = { proveedores: number; productos: number; ventas: number; stock: number };
type ListaProductos = { datos: { codigo: string }[]; pagina: { total: number | null } };
type ProveedorDeLista = { codigo: string };
type ErrorFila = { fila: number; mensaje: string };
type Analisis = { lista_para_confirmar: boolean; total_errores: number; errores: ErrorFila[]; reemplazo_pendiente?: boolean; fecha_stock_pendiente?: boolean };
type Paso = {
  estado: string;
  analisis?: Analisis | null;
  resultado?: { filas_guardadas: number; total_errores: number; errores: ErrorFila[] } | null;
  mensaje_error?: string | null;
  confirmada?: boolean;
  aviso?: string | null;
};

/** Lo que esta carga sabe responder sola: no hay ventas que reemplazar y el stock trae su fecha, así que la API no debería preguntar. */
const OPCIONES = { mapeo: {}, fusiones: [], elige_reemplazo: true, elige_fecha_stock: true };

export const TEXTO_SESION = "Tu sesión terminó. Vuelve a entrar y carga el ejemplo de nuevo.";
export const TEXTO_YA_HAY_VENTAS = "Tu empresa ya tiene ventas guardadas en esas fechas. No cargué el ejemplo encima para no borrar nada.";
export const TEXTO_TARDA = "La revisión del archivo quedó corriendo más de lo esperado. Inténtalo de nuevo en un minuto.";

function primerError(errores: ErrorFila[] | undefined, respaldo: string): string {
  const e = errores?.[0];
  if (!e) return respaldo;
  return e.fila > 0 ? `Fila ${e.fila}: ${e.mensaje}` : e.mensaje;
}

/** Por qué la revisión o la confirmación no dejó la carga guardada, en palabras; `null` si quedó guardada. */
function motivo(paso: Paso, confirmando: boolean): string | null {
  if (paso.estado === "analizando" || paso.estado === "confirmando") return TEXTO_TARDA;
  if (paso.estado === "rechazada") return paso.mensaje_error ?? "No pudimos leer el archivo del ejemplo.";
  if (confirmando) {
    if (paso.estado === "confirmada") return null;
    if (paso.aviso) return paso.aviso; // el plan gratis ya usó sus cargas del mes: el texto lo escribe la API
    if (paso.analisis?.reemplazo_pendiente) return TEXTO_YA_HAY_VENTAS;
    if (paso.mensaje_error) return paso.mensaje_error;
    return primerError(paso.resultado?.errores, "La planilla del ejemplo no se pudo guardar.");
  }
  if (paso.analisis?.lista_para_confirmar) return null;
  return primerError(paso.analisis?.errores, "La planilla del ejemplo no pasó la revisión.");
}

/**
 * Sube, revisa y confirma una planilla. Si algo falla después de declararla, la descarta: no queda una carga a medias
 * esperando. Lo ya confirmado en pasos anteriores se queda (son filas del ejemplo, con su código de ejemplo).
 */
export async function cargarPlanilla(llamar: LlamarApi, subirParte: SubirParte, planilla: PlanillaLista): Promise<ResultadoCarga> {
  const bytes = new TextEncoder().encode(planilla.contenido);
  const creada = await llamar<{ id: string; parte_max_bytes: number }>("/api/v1/cargas/previas", {
    metodo: "POST",
    cuerpo: { tipo: planilla.planilla, nombre_archivo: planilla.nombre, tamano_bytes: bytes.length },
  });
  if (!creada.ok) return { ok: false, mensaje: creada.error.mensaje };
  const ruta = `/api/v1/cargas/previas/${creada.datos.id}`;
  const fallar = async (mensaje: string): Promise<ResultadoCarga> => {
    await llamar(`${ruta}/descartar`, { metodo: "POST" }).catch(() => null);
    return { ok: false, mensaje };
  };
  const tope = creada.datos.parte_max_bytes;
  for (let numero = 0; numero * tope < bytes.length; numero++) {
    const trozo = bytes.slice(numero * tope, (numero + 1) * tope);
    const r = await subirParte(`cargas/previas/${creada.datos.id}/partes/${numero}`, trozo.buffer);
    if (r === null) return { ok: false, mensaje: TEXTO_SESION };
    if (!r.ok) {
      const cuerpo = (await r.json().catch(() => null)) as { error?: { mensaje?: string } } | null;
      return fallar(cuerpo?.error?.mensaje ?? "Se cortó la subida del archivo del ejemplo.");
    }
  }
  const revision = await llamar<Paso>(`${ruta}/analizar`, { metodo: "POST", cuerpo: OPCIONES });
  if (!revision.ok) return fallar(revision.error.mensaje);
  const problema = motivo(revision.datos, false);
  if (problema) return fallar(problema);
  const confirmacion = await llamar<Paso>(`${ruta}/confirmar`, { metodo: "POST", cuerpo: OPCIONES });
  if (!confirmacion.ok) return fallar(confirmacion.error.mensaje);
  const sinGuardar = motivo(confirmacion.datos, true);
  if (sinGuardar) return fallar(sinGuardar);
  return { ok: true, filas: confirmacion.datos.resultado?.filas_guardadas ?? planilla.filas };
}

/** El ejemplo que tiene cargado la empresa (con su rubro, si el código lo dice), o `null` si no tiene. */
export type EjemploCargado = { rubro: RubroEjemplo | null; productos: number };

/**
 * ¿La empresa tiene productos del ejemplo? Una sola llamada: busca productos cuyo código contenga la marca y se queda con
 * los que empiezan con ella. Si la API no responde, se asume que no (la franja simplemente no aparece).
 */
export async function ejemploCargado(llamar: LlamarApi): Promise<EjemploCargado | null> {
  const r = await llamar<ListaProductos>(`/api/v1/productos?q=${encodeURIComponent(PREFIJO_EJEMPLO)}&limite=5`);
  if (!r.ok) return null;
  const propio = r.datos.datos.find((p) => esCodigoDeEjemplo(p.codigo));
  return propio ? { rubro: rubroDeCodigo(propio.codigo), productos: r.datos.pagina.total ?? r.datos.datos.length } : null;
}

export type SituacionDeDatos =
  /** Nada cargado: se puede ofrecer el ejemplo. */
  | { tipo: "vacia" }
  /** Lo único que hay es del ejemplo. `completo`: ya están las cuatro planillas. */
  | { tipo: "ejemplo"; rubro: RubroEjemplo | null; completo: boolean }
  /** Hay ejemplo y también productos o proveedores que no son del ejemplo. */
  | { tipo: "mezcla"; rubro: RubroEjemplo | null }
  /** Hay datos y ninguno es del ejemplo. */
  | { tipo: "propios" }
  | { tipo: "sin_respuesta"; mensaje: string };

/** Qué hay cargado en la empresa respecto del ejemplo: decide si se ofrece, si se puede terminar o si ya no corresponde. */
export async function situacionDeDatos(llamar: LlamarApi): Promise<SituacionDeDatos> {
  const resumen = await llamar<Resumen>("/api/v1/cargas/resumen");
  if (!resumen.ok) return { tipo: "sin_respuesta", mensaje: resumen.error.mensaje };
  return situacionCon(llamar, resumen.datos);
}

/** Lo mismo, cuando quien llama ya tiene el resumen de lo cargado (`GET /api/v1/cargas/resumen`). */
export async function situacionCon(llamar: LlamarApi, d: Resumen): Promise<SituacionDeDatos> {
  if (d.proveedores + d.productos + d.ventas + d.stock === 0) return { tipo: "vacia" };
  if (d.productos > 0) {
    const ejemplo = await ejemploCargado(llamar);
    if (!ejemplo) return { tipo: "propios" };
    if (ejemplo.productos < d.productos) return { tipo: "mezcla", rubro: ejemplo.rubro };
    return { tipo: "ejemplo", rubro: ejemplo.rubro, completo: d.ventas > 0 && d.stock > 0 };
  }
  // Solo proveedores: la carga del ejemplo pudo cortarse después de la primera planilla.
  const proveedores = await llamar<ProveedorDeLista[]>("/api/v1/proveedores");
  if (!proveedores.ok) return { tipo: "sin_respuesta", mensaje: proveedores.error.mensaje };
  const delEjemplo = proveedores.datos.filter((p) => esCodigoDeEjemplo(p.codigo));
  if (delEjemplo.length === 0) return { tipo: "propios" };
  const rubro = rubroDeCodigo(delEjemplo[0].codigo);
  return delEjemplo.length < proveedores.datos.length ? { tipo: "mezcla", rubro } : { tipo: "ejemplo", rubro, completo: false };
}

/** Si en esta situación se puede cargar (o terminar de cargar) el ejemplo de `rubro`; si no, por qué. */
export function puedeCargarse(situacion: SituacionDeDatos, rubro: RubroEjemplo): { ok: true } | { ok: false; mensaje: string } {
  if (situacion.tipo === "vacia") return { ok: true };
  if (situacion.tipo === "sin_respuesta") return { ok: false, mensaje: situacion.mensaje };
  if (situacion.tipo === "ejemplo" && (situacion.rubro === null || situacion.rubro === rubro)) return { ok: true };
  if (situacion.tipo === "ejemplo") return { ok: false, mensaje: "Tu empresa ya tiene el ejemplo de otro rubro. No se cargan dos a la vez." };
  return { ok: false, mensaje: "Tu empresa ya tiene datos propios. El ejemplo solo se carga en una empresa sin datos." };
}
