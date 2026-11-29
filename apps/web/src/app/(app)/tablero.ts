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

/** Qué hace que los datos no estén al día. Las mismas reglas de la API (`compras/indicadores.py::_salud`): rojo con más de 3 días
 * sin stock o 5% negativo; amarillo con más de 1 día o 1%. */
export type CausaSalud = "stock" | "negativos";

/** El motivo concreto, en palabras del dueño, y qué fila lo causa; `null` si los datos están al día. */
export function motivoSalud(salud: Tablero["salud"]): { texto: string; causas: CausaSalud[] } | null {
  if (salud.color === "verde") return null;
  const umbralDias = salud.color === "rojo" ? 3 : 1;
  const umbralNegativos = salud.color === "rojo" ? 0.05 : 0.01;
  const causas: CausaSalud[] = [];
  if (salud.dias_sin_stock === null || salud.dias_sin_stock > umbralDias) causas.push("stock");
  if (salud.fraccion_negativos >= umbralNegativos) causas.push("negativos");
  if (causas[0] === "stock") {
    const texto =
      salud.dias_sin_stock === null
        ? "Todavía no subes tu stock: súbelo"
        : `Tu stock tiene ${salud.dias_sin_stock} ${salud.dias_sin_stock === 1 ? "día" : "días"}: sube el de hoy`;
    return { texto, causas };
  }
  if (causas[0] === "negativos") {
    const n = salud.negativos;
    return { texto: `${n} ${n === 1 ? "producto tiene" : "productos tienen"} stock negativo: revísalos`, causas };
  }
  return { texto: TEXTO_SALUD[salud.color], causas };
}

export { fecha, hora } from "../../lib/formato";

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
