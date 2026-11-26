// La carga en dos pasos (02 RF-DAT-040 a RF-DAT-046): tipos de la API y lo que no depende de la pantalla.

export const TIPOS = ["proveedores", "productos", "ventas", "stock"] as const;
export type Tipo = (typeof TIPOS)[number];
export const NOMBRE: Record<Tipo, string> = { proveedores: "Proveedores", productos: "Productos", ventas: "Ventas", stock: "Stock" };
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
};
export type AvisoMeses = "ideal" | "ok" | "sin_temporada" | "provisional" | "muy_corto";

/** El aviso de meses de ventas (`{n}` = meses que tendrá la empresa); la API manda el mismo texto a Abastín. */
export const TEXTO_AVISO_MESES: Record<AvisoMeses, string> = {
  ideal: "Con esta carga tengo {n} meses de ventas. Con eso veo bien la temporada.",
  ok: "Con esta carga tengo {n} meses de ventas. Sirve; con 24 meses vería mejor la temporada.",
  sin_temporada:
    "Con esta carga tengo solo {n} meses de ventas. Te sugiero cantidades, pero sin un año completo no veo la temporada. Lo ideal son 12 meses (mejor 24).",
  provisional:
    "Con esta carga tengo solo {n} meses de ventas. Mis cantidades serán provisionales y chicas, y tendrás que confirmarlas. Súbeme 12 meses (ideal 24).",
  muy_corto: "Tengo menos de un mes de ventas. Así no puedo sugerir cantidades: súbeme al menos 12 meses (ideal 24).",
};

export const avisoDeMeses = (a: Pick<Analisis, "aviso_meses" | "meses_total">): string | null =>
  a.aviso_meses ? TEXTO_AVISO_MESES[a.aviso_meses].replace("{n}", String(a.meses_total ?? 0)) : null;
export type Resultado = { aceptada: boolean; filas_leidas: number; filas_guardadas: number; total_errores: number; errores: ErrorFila[]; resumen: string[] };
export type EstadoCarga = {
  estado: "subiendo" | "analizando" | "lista" | "confirmando" | "confirmada" | "rechazada" | "descartada";
  analisis?: Analisis | null;
  resultado?: Resultado | null;
  mensaje_error?: string | null;
};
export type Opciones = { hoja?: string; fila_encabezado?: number; mapeo: Record<string, string | null>; fusiones: { variantes: string[]; destino: string }[] };

/** El tipo que sugiere el nombre del archivo ("ventas_octubre.csv" → ventas), o `null`. */
export function tipoDe(nombre: string): Tipo | null {
  const n = nombre.toLowerCase();
  return TIPOS.find((t) => n.includes(t.replace(/s$/, ""))) ?? null;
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
