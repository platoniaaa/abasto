// Lo que el alta pregunta del negocio y cómo se traduce a los valores que acepta la API (`esquemas/empresa.py`: `Rubro` y
// `SistemaVentas`). Lo usan el formulario, para dibujar las opciones, y la acción, para guardarlas.

export const MIN_NOMBRE = 2;
export const MAX_NOMBRE = 80;

export const MENSAJE_NOMBRE = `El nombre va de ${MIN_NOMBRE} a ${MAX_NOMBRE} letras.`;
export const MENSAJE_RUBRO = "Elige a qué se dedica tu empresa.";

/** El rubro, con los mismos valores de OB01: el ejemplo de Abastín y las sugerencias parten de aquí. */
export const RUBROS = [
  { valor: "ferreteria", texto: "Ferretería" },
  { valor: "repuestos", texto: "Repuestos automotrices" },
  { valor: "distribuidora", texto: "Distribuidora" },
  { valor: "otro", texto: "Otro" },
] as const;

export type Rubro = (typeof RUBROS)[number]["valor"];

export const esRubro = (valor: unknown): valor is Rubro => RUBROS.some((r) => r.valor === valor);

/**
 * «¿Dónde registras tus ventas?» (opcional), en palabras del dueño. La API no tiene «cuaderno» ni «un sistema, sin decir cuál»:
 * van como `otro` con su detalle, que es lo más cercano y no se pierde. Excel es `solo_excel`. Cuál sistema exactamente se
 * responde después en Configuración (OB05), si hace falta.
 */
export const SISTEMAS = [
  { valor: "sistema", texto: "Sistema de ventas", api: { sistema_ventas: "otro", sistema_ventas_detalle: "Sistema de ventas" } },
  { valor: "excel", texto: "Excel", api: { sistema_ventas: "solo_excel" } },
  { valor: "cuaderno", texto: "Cuaderno", api: { sistema_ventas: "otro", sistema_ventas_detalle: "Cuaderno" } },
  { valor: "otro", texto: "Otro", api: { sistema_ventas: "otro" } },
] as const;

export type Sistema = (typeof SISTEMAS)[number];

export const sistemaDe = (valor: unknown): Sistema | null => SISTEMAS.find((s) => s.valor === valor) ?? null;
