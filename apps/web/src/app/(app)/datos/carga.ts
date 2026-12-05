// La carga en dos pasos (02 RF-DAT-040 a RF-DAT-046): tipos de la API y lo que no depende de la pantalla.

export const TIPOS = ["proveedores", "productos", "ventas", "stock"] as const;
export type Tipo = (typeof TIPOS)[number];
export const NOMBRE: Record<Tipo, string> = { proveedores: "Proveedores", productos: "Productos", ventas: "Ventas", stock: "Stock" };
/** Para qué sirve cada planilla, en palabras de la persona. Van en el orden de `TIPOS`: cada una se apoya en la anterior. */
export const DETALLE: Record<Tipo, string> = {
  proveedores: "A quién le compras y cuántos días se demora en llegar.",
  productos: "Qué vendes, a qué costo y qué proveedor te lo trae.",
  ventas: "Qué vendiste cada día. Lo ideal son 12 meses o más.",
  stock: "Cuánto tienes hoy de cada producto.",
};
export const EXTENSIONES = [".xlsx", ".xlsm", ".xls", ".csv", ".txt"];
export const TAMANO_MAX_MB = 100;

export type Columna = {
  posicion: number;
  encabezado: string;
  campo: string | null;
  origen: "plantilla" | "recordado" | "similitud" | "persona" | "ninguno";
  similitud: number | null;
  propuesto: string | null;
};
export type Campo = { nombre: string; encabezado: string; obligatorio: boolean; ayuda: string };
export type Duplicado = { clave: string; variantes: string[]; filas: number[]; propuesto: string; existente: boolean };
export type ErrorFila = { fila: number; columna: string; mensaje: string };
/** Los problemas agrupados por tipo (textos y cifras de la API): uno por tipo, con cuántas filas y ejemplos. */
export type GrupoError = { tipo: string; columna: string; titulo: string; texto: string; cantidad: number; distintos: number; filas: number[] };
/** Un solo aviso cuando el problema es el orden de las planillas (falta subir antes productos, proveedores o sucursales). */
export type AvisoOrden = { titulo: string; texto: string; pasos: string[]; filas: number };
export type SinCantidad = "omitir" | "cero";
export type Analisis = {
  tipo: Tipo;
  hojas: { nombre: string; filas: number; reconoce: boolean }[];
  hoja: string;
  fila_encabezado: number;
  columnas: Columna[];
  campos: Campo[];
  faltantes: string[];
  granularidad: "dia" | "documento" | "mes" | null;
  filas_leidas: number;
  total_errores: number;
  errores: ErrorFila[];
  grupos_errores?: GrupoError[];
  aviso_orden?: AvisoOrden | null;
  /** Solo en ventas, si hay filas sin Cantidad: cuántas y qué se hizo con ellas en esta revisión. */
  sin_cantidad?: { filas: number; eleccion: SinCantidad | null } | null;
  columnas_ignoradas: string[];
  resumen: string[];
  duplicados: Duplicado[];
  vista_previa: { fila: number; valores: Record<string, string> }[];
  lista_para_confirmar: boolean;
  opciones?: Partial<Opciones>;
  /** Solo en ventas: los meses del archivo y los que tendrá la empresa sumando lo ya guardado (confianza T1). */
  meses_archivo?: number;
  meses_total?: number;
  aviso_meses?: AvisoMeses;
  aviso_meses_texto?: string;
  /** Solo en ventas: lo que se borraría de productos que no vienen en el archivo, o nulo si nada. Textos y cifras de la API. */
  reemplazo?: Reemplazo | null;
  /** La API volvió a preguntar al confirmar: faltaba elegir, o lo que se borraría cambió. */
  reemplazo_pendiente?: boolean;
  /** En ventas y stock: el archivo no trae Sucursal y hay más de una. */
  aviso_sucursal?: string | null;
  /** Solo en stock: el archivo no trae Fecha. Pregunta, rango de fechas y avisos, de la API. Con `opcional`, sin elegir vale la de hoy. */
  fecha_stock?: { pregunta: string; minima?: string; maxima: string; aviso_minima?: string; opcional?: boolean; por_omision?: string; aviso?: string } | null;
  /** La API volvió a preguntar al confirmar: faltaba la fecha del stock. */
  fecha_stock_pendiente?: boolean;
};
export type Modo = "periodo" | "pares";
export type Reemplazo = {
  sucursales: { sucursal_id: string; texto: string }[];
  opciones: { valor: Modo; texto: string; aviso_meses?: AvisoMeses; aviso_meses_texto?: string }[];
};
export type AvisoMeses = "ideal" | "ok" | "sin_temporada" | "provisional" | "muy_corto";

/** El aviso de meses de ventas: el texto lo arma la API (`aviso_meses_texto`), el mismo que repite Abasto. */
export const avisoDeMeses = (a: Pick<Analisis, "aviso_meses_texto">): string | null => a.aviso_meses_texto ?? null;
export type Resultado = { aceptada: boolean; filas_leidas: number; filas_guardadas: number; total_errores: number; errores: ErrorFila[]; grupos_errores?: GrupoError[]; resumen: string[] };
export type EstadoCarga = {
  estado: "subiendo" | "analizando" | "lista" | "confirmando" | "confirmada" | "rechazada" | "descartada";
  analisis?: Analisis | null;
  resultado?: Resultado | null;
  mensaje_error?: string | null;
  /** El paso se cortó a mitad (un reinicio o una conexión cortada): la carga volvió atrás con `mensaje_error` y se reintenta sin subir el archivo. */
  interrumpida?: boolean;
  /** `false` con `aviso`: el plan gratis ya usó sus cargas del mes; el archivo quedó guardado esperando (25-11-2026). */
  confirmada?: boolean;
  aviso?: string | null;
};
export type Opciones = { hoja?: string; fila_encabezado?: number; mapeo: Record<string, string | null>; fusiones: { variantes: string[]; destino: string }[]; reemplazar?: Modo; fecha_stock?: string; sin_cantidad?: SinCantidad };

/** El tipo que sugiere el nombre del archivo ("ventas_octubre.csv" → ventas), o `null`. */
export function tipoDe(nombre: string): Tipo | null {
  const n = nombre.toLowerCase();
  return TIPOS.find((t) => n.includes(t.replace(/s$/, ""))) ?? null;
}

/**
 * Los archivos en el orden en que hay que cargarlos (proveedores, productos, ventas, stock), según lo que dice su nombre. Los
 * que no se reconocen van al final, y entre iguales se respeta el orden en que la persona los eligió.
 */
export function ordenarPorTipo<T extends { name: string }>(archivos: T[]): T[] {
  const lugar = (nombre: string) => {
    const tipo = tipoDe(nombre);
    return tipo === null ? TIPOS.length : TIPOS.indexOf(tipo);
  };
  return archivos.map((archivo, i) => ({ archivo, i })).sort((a, b) => lugar(a.archivo.name) - lugar(b.archivo.name) || a.i - b.i).map((x) => x.archivo);
}

/** «Productos», «Productos y Ventas», «Productos, Ventas y Stock». */
export function enumerar(nombres: string[]): string {
  return nombres.length <= 1 ? nombres.join("") : `${nombres.slice(0, -1).join(", ")} y ${nombres.at(-1)}`;
}

export function extension(nombre: string): string {
  const punto = nombre.lastIndexOf(".");
  return punto >= 0 ? nombre.slice(punto).toLowerCase() : "";
}

/** Por qué no se puede subir el archivo, en palabras, o `null` si se puede. */
export function problemaDeArchivo(nombre: string, tamano: number): string | null {
  const ext = extension(nombre);
  if (!EXTENSIONES.includes(ext)) return "Sube un Excel (.xlsx o .xls) o un CSV (.csv o .txt).";
  if (tamano === 0) return "El archivo está vacío.";
  if (tamano > TAMANO_MAX_MB * 1024 * 1024) return `El archivo pesa más de ${TAMANO_MAX_MB} MB. Divídelo por fechas y súbelo en partes.`;
  return null;
}

/** Los trozos del archivo, de `tope` bytes cada uno, en orden. */
export function partes(tamano: number, tope: number): { numero: number; desde: number; hasta: number }[] {
  const salida = [];
  for (let numero = 0; numero * tope < tamano; numero++) salida.push({ numero, desde: numero * tope, hasta: Math.min(tamano, (numero + 1) * tope) });
  return salida;
}

/** El mapeo que muestra la pantalla: el campo de cada columna según la API (lo asignado y lo recordado). */
export function mapeoInicial(columnas: Columna[]): Record<string, string | null> {
  return Object.fromEntries(columnas.map((c) => [String(c.posicion), c.campo]));
}

/** Los campos obligatorios sin columna, con el mapeo elegido en pantalla (en ventas basta Fecha o Mes). */
export function faltantes(campos: Campo[], mapeo: Record<string, string | null>, tipo: Tipo): string[] {
  const usados = new Set(Object.values(mapeo).filter(Boolean));
  const salida = campos.filter((c) => c.obligatorio && !usados.has(c.nombre)).map((c) => c.encabezado);
  if (tipo === "ventas" && !usados.has("fecha") && !usados.has("periodo")) salida.push("Fecha (o Mes)");
  return salida;
}

/** Los campos que se eligieron para más de una columna. */
export function repetidos(mapeo: Record<string, string | null>): string[] {
  const vistos = new Map<string, number>();
  for (const campo of Object.values(mapeo)) if (campo) vistos.set(campo, (vistos.get(campo) ?? 0) + 1);
  return [...vistos].filter(([, n]) => n > 1).map(([c]) => c);
}

export const ORIGEN: Record<Columna["origen"], string> = {
  plantilla: "Reconocida",
  recordado: "Como la vez anterior",
  similitud: "Propuesta",
  persona: "Elegida por ti",
  ninguno: "Sin reconocer",
};

export const GRANULARIDAD: Record<NonNullable<Analisis["granularidad"]>, string> = {
  dia: "ventas por día",
  documento: "ventas por documento",
  mes: "ventas resumidas por mes",
};

/** Lo que se dice de unos códigos que parecen el mismo producto (02 RF-DAT-053), en palabras de quien no es técnico. */
export function textoDuplicado(d: Pick<Duplicado, "variantes" | "propuesto" | "existente">): string {
  const lista = enumerar(d.variantes.map((v) => `«${v}»`));
  const soloMayusculas = new Set(d.variantes.map((v) => v.toUpperCase())).size === 1;
  const porque = soloMayusculas ? "son el mismo producto escrito con mayúsculas y minúsculas distintas" : "parecen el mismo producto escrito distinto (con espacios, guiones o ceros de más)";
  return `${lista} ${porque}; los junto como «${d.propuesto}»${d.existente ? ", que ya está en Abasto" : ""}.`;
}
