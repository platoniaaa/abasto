/**
 * Los únicos avisos que muestra el formulario de descarga cuando la API no entregó el archivo. La dirección lleva solo el código
 * (`?error=rango_largo`) y la página lo traduce aquí: un texto inventado en un enlace nunca aparece como aviso de Abasto.
 */
export const TEXTO_DE_ERROR = {
  rango_largo: "El rango máximo es de 3 meses.",
  rango_invertido: "La fecha de inicio debe ser anterior a la de término.",
  demasiadas: "Son demasiadas órdenes para un solo archivo. Elige un rango de fechas más corto.",
  sin_ordenes: "No hay órdenes aprobadas en ese rango.",
  sin_ordenes_sucursales: "No hay órdenes aprobadas en ese rango (solo se buscan las de tus sucursales).",
  sin_permiso: "Tu rol no puede descargar órdenes para tu sistema.",
  no_encontrada: "No encontré esa orden.",
  limite: "Llegaste al máximo de descargas por hora. Inténtalo de nuevo en un rato.",
  general: "No se pudo armar el archivo. Revisa los filtros e inténtalo de nuevo.",
} as const;

export type CodigoError = keyof typeof TEXTO_DE_ERROR;

export function esCodigoError(valor: unknown): valor is CodigoError {
  return typeof valor === "string" && Object.prototype.hasOwnProperty.call(TEXTO_DE_ERROR, valor);
}

/** El texto de un código de la dirección; `null` si el código no es uno de los conocidos. */
export function textoDeError(codigo: string | undefined): string | null {
  return esCodigoError(codigo) ? TEXTO_DE_ERROR[codigo] : null;
}
