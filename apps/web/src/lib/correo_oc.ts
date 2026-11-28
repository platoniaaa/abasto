// El correo de la OC que rebotó (04 RF-COM-011.CA6; docs/superpowers/specs/2026-11-27-rebotes.md). La OC no cambia de estado:
// solo se avisa que el correo no le llegó al proveedor y qué hacer.

export const TEXTO_CORREO_REBOTADO =
  "El correo a este proveedor rebotó: no le llegó. Revisa su correo de pedidos y envíale la OC por otro medio (descarga el PDF o el Excel).";

const CON_CORREO = new Set(["aprobada", "enviada", "recepcion_parcial", "cerrada", "cerrada_con_faltante"]);

export function avisoCorreoOc(estado: string, correoEstado: string | null): { etiqueta: string; texto: string } | null {
  if (correoEstado !== "rebotado" || !CON_CORREO.has(estado)) return null;
  return { etiqueta: "Correo rebotado", texto: TEXTO_CORREO_REBOTADO };
}
