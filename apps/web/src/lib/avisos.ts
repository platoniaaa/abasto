// La bandeja de avisos y sus preferencias (01 RF-PLAT-110 y RF-PLAT-111).

export type AvisoBandeja = {
  id: string;
  evento: string;
  texto: string;
  entidad: string | null;
  entidad_id: string | null;
  leida_en: string | null;
  creado_en: string;
};

export type Preferencia = { evento: string; por_correo: boolean; es_obligatorio: boolean; por_defecto: boolean };

/** Los avisos opcionales que Abasto emite hoy. Los demás del catálogo no se ofrecen hasta que existan. */
const NOMBRE_EVENTO: Readonly<Record<string, string>> = {
  "oc.por_aprobar": "Una orden de compra espera tu aprobación",
  "oc.atrasada": "Una orden de compra está atrasada",
  "ia.tope_cercano": "Abastín se acerca a su tope del mes",
  "ia.tope_alcanzado": "Abastín llegó a su tope del mes",
  "invitacion.aceptada": "Alguien aceptó tu invitación",
  "empresa.limite_alcanzado": "La empresa llegó a un límite de su plan",
  "empresa.creada": "Se creó una empresa",
};

/** De esos, los que también salen como notificación en el teléfono (`EVENTOS_PUSH` de la API). */
const EN_EL_TELEFONO: ReadonlySet<string> = new Set(["oc.por_aprobar", "oc.atrasada", "ia.tope_alcanzado"]);

/** Las preferencias que la persona puede cambiar en pantalla, con su nombre y por dónde llega cada una. */
export function elegibles(preferencias: readonly Preferencia[]): (Preferencia & { nombre: string; medio: string })[] {
  return preferencias.flatMap((p) => {
    const nombre = NOMBRE_EVENTO[p.evento];
    return nombre && !p.es_obligatorio ? [{ ...p, nombre, medio: EN_EL_TELEFONO.has(p.evento) ? "correo y teléfono" : "solo correo" }] : [];
  });
}

/** La pantalla de lo que causó el aviso, o `null` si no tiene una. Solo rutas internas. */
export function rutaDeAviso(aviso: Pick<AvisoBandeja, "entidad" | "entidad_id">): string | null {
  if (aviso.entidad === "orden_compra" && aviso.entidad_id) return `/ordenes/${encodeURIComponent(aviso.entidad_id)}`;
  return null;
}

/** Los errores que las pantallas de avisos muestran: por la URL solo viaja el código, nunca un texto. */
const ERRORES = {
  no_encontrado: "Ese aviso no está en tu bandeja de esta empresa.",
  no_guardado: "No pudimos guardar el cambio. Prueba de nuevo.",
} as const;

/** El código para la URL de un error de la API. */
export function codigoDeError(codigoApi: string): keyof typeof ERRORES {
  return codigoApi === "NO_ENCONTRADO" ? "no_encontrado" : "no_guardado";
}

/** El texto de un código que llega por la URL; `null` si no es uno de la lista. */
export function textoDeError(codigo: string | undefined): string | null {
  return codigo !== undefined && Object.hasOwn(ERRORES, codigo) ? ERRORES[codigo as keyof typeof ERRORES] : null;
}

/** `Avisos`, `Avisos (3)` o `Avisos (9+)`: el contador del menú. */
export function textoContador(noLeidos: number): string {
  if (noLeidos <= 0) return "Avisos";
  return `Avisos (${noLeidos > MAXIMO_CONTADOR ? `${MAXIMO_CONTADOR}+` : noLeidos})`;
}

/** Hasta cuántos avisos sin leer se muestran con su número; se piden `MAXIMO_CONTADOR + 1` a la API. */
export const MAXIMO_CONTADOR = 9;

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** El id de un aviso que llega por la URL o un formulario, o `null` si no es un UUID. */
export function idDeAviso(valor: unknown): string | null {
  return typeof valor === "string" && UUID.test(valor) ? valor : null;
}
