import type { components } from "../../../../api/esquema";

export type Formato = components["schemas"]["FormatoOC"];
export type Plantillas = components["schemas"]["Plantillas"];
export type Clave = components["schemas"]["ColumnaFormatoOC"]["clave"];

/** N° OC, Código producto, Cantidad y Aviso siempre van en el archivo (Aviso: para que nunca falte un dato sin decirlo). */
export const OBLIGATORIAS: ReadonlySet<string> = new Set(["numero_oc", "producto_codigo", "cantidad", "aviso"]);

/** Qué dato lleva cada columna, en palabras: se ve aunque la columna se renombre. */
export const DATO_DE_COLUMNA: Record<Clave, string> = {
  numero_oc: "Número de la orden de compra",
  fecha_oc: "Fecha en que se aprobó la orden",
  sucursal_codigo: "Tu código de la sucursal que recibe",
  sucursal_nombre: "Nombre de la sucursal que recibe",
  proveedor_rut: "RUT del proveedor",
  proveedor_codigo: "Tu código del proveedor",
  proveedor_nombre: "Nombre del proveedor",
  producto_codigo: "Tu código del producto",
  codigo_proveedor: "Código del producto en el catálogo del proveedor",
  descripcion: "Descripción del producto",
  unidad: "Unidad en que se pide",
  cantidad: "Cantidad pedida",
  precio_unitario_neto: "Precio unitario sin IVA",
  total_neto: "Total de la línea sin IVA",
  fecha_esperada: "Fecha en que se espera que llegue",
  tipo_linea: "Reposición, para cliente o pedido de sucursal (un producto puede venir en más de una línea)",
  observacion: "Observación de la línea",
  aviso: "Qué dato le falta a la línea, si le falta alguno",
};

/** Una línea inventada para la vista previa (no son datos de ninguna empresa). */
const EJEMPLO: Record<Clave, string | number> = {
  numero_oc: "1024",
  fecha_oc: "2026-12-05",
  sucursal_codigo: "S01",
  sucursal_nombre: "Casa matriz",
  proveedor_rut: "76123451-K",
  proveedor_codigo: "PRV-1",
  proveedor_nombre: "Ferretera Ejemplo SpA",
  producto_codigo: "000123",
  codigo_proveedor: "FE-9",
  descripcion: "Tornillo 3/8",
  unidad: "unidad",
  cantidad: 12.5,
  precio_unitario_neto: 1500,
  total_neto: 18750,
  fecha_esperada: "2026-12-10",
  tipo_linea: "Reposición",
  observacion: "",
  aviso: "",
};

function celdaDeEjemplo(clave: Clave, formato: Formato): string {
  const valor = EJEMPLO[clave];
  if (typeof valor === "number") return String(valor).replace(".", formato.separador_decimal);
  if (/^\d{4}-\d{2}-\d{2}$/.test(valor) && formato.formato_fecha === "dd-mm-aaaa") return valor.split("-").reverse().join("-");
  return /[;,"]/.test(valor) ? `"${valor.replaceAll('"', '""')}"` : valor;
}

/** Cómo se ve el CSV con ese formato: el encabezado (si va) y una línea de ejemplo, con sus separadores, fechas y decimales. */
export function vistaPrevia(formato: Formato): string[] {
  const nombre = (texto: string) => (/[;,"]/.test(texto) ? `"${texto.replaceAll('"', '""')}"` : texto);
  const fila = formato.columnas.map((c) => celdaDeEjemplo(c.clave, formato)).join(formato.separador);
  return formato.encabezado ? [formato.columnas.map((c) => nombre(c.nombre)).join(formato.separador), fila] : [fila];
}

/** El formato que arma la pantalla: el orden viene en los `orden` ocultos; «Subir» y «Bajar» mueven una columna antes de guardar. */
export function formatoDelFormulario(datos: FormData, actual: Formato, plantillas: Plantillas): Formato {
  const plantilla = datos.get("plantilla") === "generica" ? "generica" : "chile";
  // Cambiar de plantilla parte de cero con esa plantilla: columnas, fechas y decimales.
  if (plantilla !== actual.plantilla) return plantillas[plantilla];
  const orden = datos.getAll("orden").map(String) as Clave[];
  const marcadas = new Set(datos.getAll("incluir").map(String));
  const sale = (clave: Clave | undefined) => clave !== undefined && (marcadas.has(clave) || OBLIGATORIAS.has(clave));
  const [movida, direccion] = String(datos.get("mover") ?? "").split(":");
  const i = orden.indexOf(movida as Clave);
  const j = direccion === "arriba" ? i - 1 : i + 1;
  // Solo se mueve entre columnas que salen: mover una que no sale no cambiaría nada del archivo.
  if (i >= 0 && j >= 0 && j < orden.length && sale(orden[i]) && sale(orden[j])) [orden[i], orden[j]] = [orden[j], orden[i]];
  const columnas = orden
    .filter((clave) => sale(clave))
    .map((clave) => ({ clave, nombre: String(datos.get(`nombre_${clave}`) ?? "").trim() || clave }));
  return {
    plantilla,
    columnas,
    separador: datos.get("separador") === "," ? "," : ";",
    formato_fecha: datos.get("formato_fecha") === "aaaa-mm-dd" ? "aaaa-mm-dd" : "dd-mm-aaaa",
    separador_decimal: datos.get("separador_decimal") === "." ? "." : ",",
    encabezado: datos.get("encabezado") === "si",
  };
}

/** El nombre que se repite entre las columnas (sin importar mayúsculas ni espacios), o `null`: tu sistema no las distinguiría. */
export function nombreRepetido(formato: Formato): string | null {
  const vistos = new Set<string>();
  for (const columna of formato.columnas) {
    const nombre = columna.nombre.trim().toLocaleLowerCase("es-CL");
    if (vistos.has(nombre)) return columna.nombre;
    vistos.add(nombre);
  }
  return null;
}

/** Si «Subir» o «Bajar» movió de verdad la columna (no se mueve una que no sale, ni la primera hacia arriba). */
export function seMovio(datos: FormData, actual: Formato, plantillas: Plantillas): boolean {
  if (!datos.get("mover")) return false;
  const sinMover = new FormData();
  for (const [clave, valor] of datos.entries()) if (clave !== "mover") sinMover.append(clave, valor);
  const con = formatoDelFormulario(datos, actual, plantillas).columnas.map((c) => c.clave);
  const sin = formatoDelFormulario(sinMover, actual, plantillas).columnas.map((c) => c.clave);
  return con.join() !== sin.join();
}

/** Si dos formatos sacan el mismo archivo (mismas columnas, nombres, orden, separadores, fechas, decimales y encabezado). */
export function mismoFormato(a: Formato, b: Formato): boolean {
  const columnas = (f: Formato) => JSON.stringify(f.columnas.map((c) => [c.clave, c.nombre]));
  return (
    a.plantilla === b.plantilla &&
    columnas(a) === columnas(b) &&
    a.separador === b.separador &&
    a.formato_fecha === b.formato_fecha &&
    a.separador_decimal === b.separador_decimal &&
    a.encabezado === b.encabezado
  );
}
