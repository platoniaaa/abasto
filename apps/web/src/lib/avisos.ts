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

/** Las preferencias que la persona puede cambiar en pantalla, con su nombre. */
export function elegibles(preferencias: readonly Preferencia[]): (Preferencia & { nombre: string })[] {
  return preferencias.flatMap((p) => {
    const nombre = NOMBRE_EVENTO[p.evento];
    return nombre && !p.es_obligatorio ? [{ ...p, nombre }] : [];
  });
}

/** La pantalla de lo que causó el aviso, o `null` si no tiene una. Solo rutas internas. */
export function rutaDeAviso(aviso: Pick<AvisoBandeja, "entidad" | "entidad_id">): string | null {
  if (aviso.entidad === "orden_compra" && aviso.entidad_id) return `/ordenes/${encodeURIComponent(aviso.entidad_id)}`;
  return null;
}

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** El id de un aviso que llega por la URL o un formulario, o `null` si no es un UUID. */
export function idDeAviso(valor: unknown): string | null {
  return typeof valor === "string" && UUID.test(valor) ? valor : null;
}
