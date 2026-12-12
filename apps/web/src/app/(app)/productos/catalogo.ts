// Productos y proveedores desde la app, sin planilla (especificación del 27-11-2026): tipos de la API y funciones puras para
// armar el cuerpo de cada formulario y los textos. Las reglas las vuelve a revisar la API (las mismas de la planilla).
import type { components } from "../../../api/esquema";
import { numero, numeroParaCampo } from "../proveedores/ficha";

export type Producto = components["schemas"]["ProductoSalida"];
export type ProductoFila = components["schemas"]["ProductoFila"];
export type ListaProductos = components["schemas"]["RespuestaLista_ProductoFila_"];
export type ProveedorDeLista = { id: string; codigo: string; nombre: string };

export const ESTADOS: [string, string][] = [
  ["activo", "Activo"],
  ["descontinuado", "Descontinuado"],
  ["liquidacion", "En liquidación"],
  ["solo_a_pedido", "Solo a pedido"],
];

export function textoEstado(estado: string): string {
  return ESTADOS.find(([v]) => v === estado)?.[1] ?? estado;
}

/** Cómo se llama cada campo en pantalla, para decir cuál está mal. */
export const ETIQUETAS: Record<string, string> = {
  codigo: "Código",
  descripcion: "Descripción",
  costo_unitario_clp: "Costo unitario",
  unidad_base: "Unidad",
  estado_ciclo_vida: "Estado",
  vida_util_dias_corridos: "Vida útil",
  proveedor_id: "Proveedor principal",
  moq: "Mínimo de compra",
  multiplo: "Múltiplo",
  factor: "Unidades por unidad de compra",
  unidad_compra: "Unidad de compra",
  nombre: "Nombre",
  plazo_declarado_dias_corridos: "Plazo de entrega",
  monto_minimo_clp: "Monto mínimo",
  moq_defecto: "Mínimo por producto",
  multiplo_defecto: "Múltiplo",
  costo_pedir_clp: "Costo de pedir",
  cada_dias_habiles: "Cada cuántos días hábiles",
  dias_pedido: "Días en que le pides",
  dias_despacho: "Días en que despacha",
  contacto_telefono: "Teléfono",
  correo_pedidos: "Correo de pedidos",
  whatsapp_pedidos: "WhatsApp de pedidos",
  portal_url: "Portal B2B",
};

type ErrorDeApi = { mensaje: string; campos?: { campo: string; mensaje: string }[] };

/** El error en palabras: con el campo si la API dijo cuál («Costo unitario: …»). */
export function textoDeError(error: ErrorDeApi): string {
  const campo = error.campos?.[0];
  if (!campo) return error.mensaje;
  const etiqueta = ETIQUETAS[campo.campo.split(/[.[]/)[0] ?? ""];
  return etiqueta ? `${etiqueta}: ${campo.mensaje}` : campo.mensaje;
}

/** Lo que llevaba el formulario, para no perderlo si la API dice que algo está mal. Las casillas pueden venir repetidas. */
export type Valores = Record<string, string[]>;

export type EstadoCatalogo = { error: string | null; valores: Valores | null; clave: string };

export function valoresDe(datos: FormData): Valores {
  const valores: Valores = {};
  for (const [nombre, valor] of datos.entries()) {
    if (typeof valor === "string" && nombre !== "clave") (valores[nombre] ??= []).push(valor);
  }
  return valores;
}

const texto = (datos: FormData, campo: string) => (datos.has(campo) ? String(datos.get(campo) ?? "").trim() : null);

/** El cuerpo del POST (`nuevo`) o del PATCH de un producto desde su formulario. Las casillas que no vienen marcadas son «No». */
export function cuerpoDeProducto(datos: FormData, nuevo: boolean): Record<string, unknown> {
  const cuerpo: Record<string, unknown> = {};
  if (nuevo) cuerpo.codigo = texto(datos, "codigo") ?? "";
  const descripcion = texto(datos, "descripcion");
  if (descripcion !== null) cuerpo.descripcion = descripcion;
  // Al crear, una unidad vacía toma la de partida («unidad»); al cambiar, vacía es un error que la API explica.
  const unidad = texto(datos, "unidad_base");
  if (unidad !== null && (unidad !== "" || !nuevo)) cuerpo.unidad_base = unidad;
  const costo = texto(datos, "costo_unitario_clp");
  if (costo) cuerpo.costo_unitario_clp = numero(costo);
  else if (costo !== null && !nuevo) cuerpo.costo_unitario_clp = null;
  const estado = texto(datos, "estado_ciclo_vida");
  if (estado) cuerpo.estado_ciclo_vida = estado;
  for (const campo of ["es_critico", "es_fraccionable", "es_estacional_declarado"]) cuerpo[campo] = datos.get(campo) === "on";
  const vida = texto(datos, "vida_util_dias_corridos");
  if (vida !== null) cuerpo.vida_util_dias_corridos = vida === "" ? null : numero(vida);
  const proveedor = texto(datos, "proveedor_id");
  if (proveedor) cuerpo.proveedor_id = proveedor;
  // Los datos de compra van con el proveedor principal: sin proveedor, no se mandan.
  if (proveedor || !nuevo) {
    for (const campo of ["moq", "multiplo", "factor"]) {
      const v = texto(datos, campo);
      if (v !== null) cuerpo[campo] = v === "" ? null : numero(v);
    }
    const compra = texto(datos, "unidad_compra");
    if (compra !== null) cuerpo.unidad_compra = compra === "" ? null : compra;
  }
  return cuerpo;
}

/** Los valores con que se abre el formulario: los del producto guardado, o los de partida de la planilla. */
export function valoresDeProducto(p: Producto | null): Valores {
  if (p === null) return { unidad_base: ["unidad"], estado_ciclo_vida: ["activo"] };
  const v = (x: string | null | undefined) => (x === null || x === undefined ? [] : [x]);
  // Los números, a la chilena («1260,504»): al guardar pasan por `numero()`, que lee el punto como separador de miles.
  const n = (x: number | null | undefined) => (x === null || x === undefined ? [] : [numeroParaCampo(x)]);
  const marca = (b: boolean) => (b ? ["on"] : []);
  return {
    descripcion: v(p.descripcion),
    costo_unitario_clp: n(p.costo_unitario_clp),
    unidad_base: v(p.unidad_base),
    estado_ciclo_vida: v(p.estado_ciclo_vida),
    vida_util_dias_corridos: n(p.vida_util_dias_corridos),
    es_critico: marca(p.es_critico),
    es_fraccionable: marca(p.es_fraccionable),
    es_estacional_declarado: marca(p.es_estacional_declarado),
    proveedor_id: v(p.proveedor_id),
    moq: n(p.moq),
    multiplo: n(p.multiplo),
    factor: n(p.factor),
    unidad_compra: v(p.unidad_compra),
  };
}
