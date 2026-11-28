// Leer los parámetros de la dirección en las pantallas con filtros.

export type Consulta = Record<string, string | string[] | undefined>;

/** Los valores de un parámetro que puede venir repetido (las casillas) o separado por comas (los enlaces de página). */
export const lista = (valor: string | string[] | undefined) => [valor ?? []].flat().flatMap((v) => v.split(",")).filter(Boolean);

export const uno = (valor: string | string[] | undefined) => [valor ?? []].flat()[0]?.trim() ?? "";
