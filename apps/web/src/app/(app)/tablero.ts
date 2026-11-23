// Lo que devuelve `GET /api/v1/indicadores/tablero`.
export type Tablero = {
  datos: { empresa: string; proveedores: number; productos: number; ventas: number; ventas_hasta: string | null; stock: number; stock_fecha: string | null };
  corrida: { fecha_corte: string; creado_en: string; dias_ventana: number } | null;
  semaforo: {
    total: number;
    riesgo: number;
    en_cero: number;
    sobrestock: number;
    en_rango: number;
    plata_exceso: number;
    compra: number;
    productos_compra: number;
    proveedores_compra: number;
    ya_en_orden: number;
    inventario: number;
    negativos: number;
  } | null;
  indicadores: { dias_de_inventario: number | null; sin_movimiento_clp: number } | null;
  indicadores_04: Indicador04[];
  salud: { color: "verde" | "amarillo" | "rojo"; dias_sin_stock: number | null; negativos: number; total: number; fraccion_negativos: number };
  borradores: { id: string; numero: number; proveedor: string; sucursal: string; total: number }[];
};

export const TEXTO_SALUD = { verde: "Datos al día", amarillo: "Revisa tus datos", rojo: "Datos con problemas" } as const;

/** `2026-11-04` como `04-11-2026`. */
export const fecha = (iso: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("-") : "—");

export const hora = (iso: string) => new Date(iso).toLocaleTimeString("es-CL", { hour: "2-digit", minute: "2-digit", timeZone: "America/Santiago" });

/** Uno de los 7 indicadores de 04 §3.9: calculado con los datos cargados o con el motivo de por qué falta. */
export type Indicador04 = {
  clave: string;
  titulo: string;
  grupo: string;
  estado: "calculado" | "faltan_datos";
  valor: number | null;
  unidad: string | null;
  texto: string | null;
  motivo: string | null;
  como_se_calcula: string;
  detalle: Record<string, unknown>;
};
