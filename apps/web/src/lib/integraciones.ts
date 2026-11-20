// Tipos y textos de los conectores (02 RF-DAT-200 a RF-DAT-204). Nunca llegan credenciales: solo su pista ("…3f9a").

export type CampoCredencial = { nombre: string; etiqueta: string; ayuda: string; obligatorio: boolean };

export type FichaConector = {
  tipo: "bsale" | "defontana" | "archivo" | "webhook";
  nombre: string;
  descripcion: string;
  pasos: string[];
  credenciales: CampoCredencial[];
  con_api: boolean;
  tipos_dato: string[];
};

export type ResumenTipo = {
  tipo: string;
  leidas: number;
  guardadas: number;
  omitidas: number;
  errores: string[];
  avisos: string[];
  esperando_mapeo: boolean;
};

export type Ejecucion = {
  id: string;
  disparo: string;
  resultado: string;
  intentos: number;
  iniciada_en: string;
  terminada_en: string | null;
  detalle: { tipos?: ResumenTipo[]; mensaje?: string };
  mensaje_error: string | null;
};

export type Conector = {
  id: string;
  tipo: FichaConector["tipo"];
  nombre: string;
  activo: boolean;
  credenciales_pista: string | null;
  con_credenciales: boolean;
  configuracion: { dias_historia_inicial?: number; fuentes?: { tipo: string; url?: string; carpeta?: string; patron?: string }[] };
  mapeo_sucursales: Record<string, string>;
  avance: Record<string, unknown>;
  frecuencia_minutos: number;
  proxima_ejecucion_en: string | null;
  ultima_ejecucion_en: string | null;
  ultima_exitosa_en: string | null;
  conexion_probada_en: string | null;
  fallas_seguidas: number;
  ultimo_error: string | null;
  revision: number;
  ficha: FichaConector;
  receptor?: { ruta: string };
  ejecuciones?: Ejecucion[];
  sucursales_abasto?: { codigo: string; nombre: string }[];
};

export type Prueba = {
  ok: boolean;
  mensaje: string;
  sucursales_externas: { id: string; nombre: string }[];
  mapeo_propuesto: Record<string, string>;
};

/** Para el panel del fundador: el estado técnico, sin credenciales ni configuración. */
export type ConectorPanel = {
  id: string;
  tipo: string;
  nombre: string;
  activo: boolean;
  con_credenciales: boolean;
  conexion_probada_en: string | null;
  ultima_ejecucion_en: string | null;
  ultima_exitosa_en: string | null;
  proxima_ejecucion_en: string | null;
  fallas_seguidas: number;
  ultimo_error: string | null;
  sucursales_mapeadas: number;
};

export const RESULTADO: Record<string, { texto: string; chip: string }> = {
  en_curso: { texto: "En curso", chip: "gris" },
  exitosa: { texto: "Bien", chip: "verde" },
  parcial: { texto: "Con avisos", chip: "amarillo" },
  esperando_mapeo: { texto: "Falta enseñar columnas", chip: "amarillo" },
  fallida: { texto: "Falló", chip: "rojo" },
};

export const DISPARO: Record<string, string> = {
  programada: "Automática",
  manual: "A mano",
  webhook: "Envío del sistema",
  prueba: "Prueba de conexión",
};

export const TIPO_DATO: Record<string, string> = {
  proveedores: "Proveedores",
  productos: "Productos",
  stock: "Stock",
  ventas: "Ventas",
  compras: "Compras",
};

export const FRECUENCIAS: [number, string][] = [
  [15, "Cada 15 minutos"],
  [60, "Cada hora"],
  [240, "Cada 4 horas"],
  [720, "Dos veces al día"],
  [1440, "Una vez al día"],
];

/** "Bien", "Con avisos (3 errores)"…: el estado del conector en una frase, para la tarjeta y el panel. */
export function estadoConector(c: Pick<Conector, "activo" | "fallas_seguidas" | "ultimo_error" | "ultima_exitosa_en">): {
  texto: string;
  chip: string;
} {
  if (!c.activo) return { texto: "Pausado", chip: "gris" };
  if (c.fallas_seguidas > 0) return { texto: `Con error (${c.fallas_seguidas} seguidas)`, chip: "rojo" };
  if (c.ultimo_error) return { texto: "Con avisos", chip: "amarillo" };
  if (!c.ultima_exitosa_en) return { texto: "Sin sincronizar", chip: "gris" };
  return { texto: "Conectado", chip: "verde" };
}

export const fechaHora = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleString("es-CL", { timeZone: "America/Santiago", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" })
    : "—";

/** Las fuentes del conector por archivo, desde el formulario: una por tipo de dato, con URL o carpeta. */
export function fuentesDesdeFormulario(datos: FormData): { tipo: string; url?: string; carpeta?: string; patron?: string }[] {
  const fuentes: { tipo: string; url?: string; carpeta?: string; patron?: string }[] = [];
  for (const tipo of ["proveedores", "productos", "stock", "ventas"]) {
    const ubicacion = String(datos.get(`fuente_${tipo}`) ?? "").trim();
    if (!ubicacion) continue;
    if (ubicacion.startsWith("https://")) fuentes.push({ tipo, url: ubicacion });
    else fuentes.push({ tipo, carpeta: ubicacion, patron: String(datos.get(`patron_${tipo}`) ?? "").trim() || "*" });
  }
  return fuentes;
}
