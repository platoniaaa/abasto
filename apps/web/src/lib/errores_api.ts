// Formato único de error de la API (07 RF-API-003.CA1).

export interface CampoErrorApi {
  campo: string;
  codigo: string;
  mensaje: string;
}

export interface ErrorApi {
  codigo: string;
  mensaje: string;
  detalle: Record<string, unknown>;
  campos: CampoErrorApi[];
  traza_id: string;
}

export function esErrorApi(valor: unknown): valor is ErrorApi {
  if (typeof valor !== "object" || valor === null) return false;
  const v = valor as Record<string, unknown>;
  return (
    typeof v.codigo === "string" &&
    typeof v.mensaje === "string" &&
    typeof v.traza_id === "string" &&
    Array.isArray(v.campos) &&
    typeof v.detalle === "object" &&
    v.detalle !== null
  );
}

/** El primer mensaje de cada campo; la ruta JSON del campo se deja tal cual. */
export function mensajesPorCampo(error: ErrorApi): Record<string, string> {
  const mensajes: Record<string, string> = {};
  for (const { campo, mensaje } of error.campos) mensajes[campo] ??= mensaje;
  return mensajes;
}
