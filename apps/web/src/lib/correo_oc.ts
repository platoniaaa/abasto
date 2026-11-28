// El correo de la OC que rebotó (04 RF-COM-011.CA6; docs/superpowers/specs/2026-11-27-rebotes.md). La OC no cambia de estado:
// solo se avisa que el correo no le llegó al proveedor y qué hacer. Una OC anulada cuyo aviso de anulación no salió o rebotó
// lo dice igual, para que nadie crea que el proveedor quedó avisado (spec 2026-11-27-rebotes, §5).

export const TEXTO_CORREO_REBOTADO =
  "El correo a este proveedor rebotó: no le llegó. Revisa su correo de pedidos y envíale la OC por otro medio (descarga el PDF o el Excel).";

export const TEXTO_ANULACION_SIN_AVISO =
  "El proveedor no recibió por correo el aviso de esta anulación. Si ya tenía la OC, avísale tú por teléfono o WhatsApp para que no la despache.";

const CON_CORREO = new Set(["aprobada", "enviada", "recepcion_parcial", "cerrada", "cerrada_con_faltante"]);

export function avisoCorreoOc(estado: string, correoEstado: string | null): { etiqueta: string; texto: string } | null {
  if (estado === "anulada") {
    if (correoEstado !== "fallido" && correoEstado !== "rebotado") return null;
    return { etiqueta: "Aviso al proveedor sin enviar", texto: TEXTO_ANULACION_SIN_AVISO };
  }
  if (correoEstado !== "rebotado" || !CON_CORREO.has(estado)) return null;
  return { etiqueta: "Correo rebotado", texto: TEXTO_CORREO_REBOTADO };
}
