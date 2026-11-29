// De qué está hecho el ejemplo de cada rubro: proveedores y productos inventados, con nombres genéricos (sin marcas, sin
// empresas reales y sin nombres de clientes) y con la forma en que se vende cada producto.

/** Cuándo se vende más: `plana` es parejo todo el año. */
export type Temporada = "plana" | "verano" | "invierno" | "primavera" | "fiestas";

export type ProductoEjemplo = {
  descripcion: string;
  unidad: string;
  /** CLP sin IVA. */
  costo: number;
  /** De cada 100 días abiertos, en cuántos se vende (1 a 95). */
  rotacion: number;
  /** Unidades promedio que salen un día con venta (1 o más). */
  porVenta: number;
  temporada: Temporada;
  /** Se compra de a tantas unidades (una caja, un pallet). */
  multiplo?: number;
  /** «No me puede faltar nunca». */
  critico?: boolean;
};

export type ProveedorEjemplo = {
  nombre: string;
  /** Días corridos desde que se le pide hasta que llega. */
  plazoDias: number;
  /** Como se escribe en la planilla: «lun, jue» o «cada 10». Sin dato, se le pide cualquier día. */
  diasPedido?: string;
  /** CLP sin IVA por pedido. */
  montoMinimo?: number;
  /** Lo que cuesta cada pedido (flete o ir a buscarlo), en CLP. */
  costoPedir: number;
  formaEnvio: "despacho" | "retiro";
  productos: ProductoEjemplo[];
};

export type CatalogoEjemplo = {
  /** Cuánto se vende cada día de la semana respecto de un día normal (0 = domingo … 6 = sábado); 0 es cerrado. */
  semana: readonly [number, number, number, number, number, number, number];
  proveedores: ProveedorEjemplo[];
};

type Extra = { temporada?: Temporada; multiplo?: number; critico?: boolean };

/** Una fila del catálogo, escrita corta. */
export function p(descripcion: string, unidad: string, costo: number, rotacion: number, porVenta: number, extra: Extra = {}): ProductoEjemplo {
  return { descripcion, unidad, costo, rotacion, porVenta, temporada: extra.temporada ?? "plana", multiplo: extra.multiplo, critico: extra.critico };
}

/**
 * Cuánto se vende en cada mes (enero a diciembre) respecto de un mes normal, con las estaciones de Chile: la pintura y el
 * jardín suben en primavera, el riego y los ventiladores en verano, las estufas y las baterías en invierno, el carbón para
 * el 18 y las fiestas de fin de año.
 */
export const FACTOR_POR_MES: Record<Temporada, readonly number[]> = {
  plana: [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
  verano: [1.5, 1.4, 1.1, 0.8, 0.6, 0.5, 0.5, 0.6, 0.8, 1.1, 1.4, 1.6],
  invierno: [0.5, 0.5, 0.7, 1.0, 1.4, 1.7, 1.7, 1.4, 1.0, 0.7, 0.5, 0.5],
  primavera: [1.1, 1.0, 0.9, 0.8, 0.7, 0.6, 0.7, 0.9, 1.2, 1.4, 1.4, 1.3],
  fiestas: [1.3, 1.2, 0.9, 0.7, 0.6, 0.5, 0.6, 0.8, 1.6, 1.1, 1.2, 1.7],
};
