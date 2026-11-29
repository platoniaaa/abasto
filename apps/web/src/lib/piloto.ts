// El piloto gratuito y limitado. Con `EN_PILOTO` en `false` desaparecen los dos avisos y vuelven los mensajes de contratación; los
// textos legales se cambian con una versión nueva (`legal/modelo.ts`).
export const EN_PILOTO: boolean = true;

/** En «Plan y soporte», si no hay un pago pendiente de verdad: contratar sigue visible, pero en el piloto no se cobra. Los correos dicen lo mismo (`piloto.py`). */
export const AVISO_PILOTO_PLAN: string | null = EN_PILOTO
  ? "Estás en el piloto gratuito: no se cobra nada y no tienes que transferir ni pagar; los precios son una referencia. «Contratar» solo registra tu solicitud."
  : null;

/** En «Cargas»: qué datos se pueden subir. */
export const AVISO_PILOTO_CARGA: string | null = EN_PILOTO
  ? "Piloto gratuito: sube solo datos de ejemplo. Los textos legales todavía no tienen revisión, así que no cargues datos de clientes reales."
  : null;

/** En Inicio, bajo «Sube tus planillas»: lo mismo que el aviso de Cargas, para no pedir datos reales en una pantalla y prohibirlos en la siguiente. */
export const DETALLE_PILOTO_PLANILLAS: string | null = EN_PILOTO
  ? "Proveedores, productos, ventas y stock. En el piloto, sube planillas de ejemplo o sin datos de tus clientes."
  : null;

/** Lo que se dice al contratar: en el piloto solo queda la solicitud. */
export function mensajeContratado(plan: string): string {
  return EN_PILOTO ? `Registramos tu solicitud del plan ${plan}. En el piloto no se cobra.` : `¡Listo! Contrataste el plan ${plan}.`;
}
