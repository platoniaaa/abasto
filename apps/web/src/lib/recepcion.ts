// La pregunta diaria «¿Llegó el pedido?» (04 RF-COM-035): sus tipos y textos, compartidos por Inicio, el detalle de la OC y la
// tarjeta del chat. Las cantidades y las fechas las decide la persona; la API registra la recepción con su servicio de siempre.
import type { components } from "../api/esquema";

export type PreguntaRecepcion = components["schemas"]["PreguntaRecepcionSalida"];
export type RespuestaRecepcion = components["schemas"]["RespuestaRecepcionSalida"];
export type TarjetaRecepcion = components["schemas"]["PreguntaRecepcionTarjeta"];

export const TITULO_RECEPCION = "¿Llegaron tus pedidos?";
export const BAJADA_RECEPCION = "Confirma lo que llegó para que tu stock en camino quede al día.";
export const BOTON_COMPLETO = "Llegó completo";
export const BOTON_PARCIAL = "Llegó parcial";
export const BOTON_NO_LLEGO = "No ha llegado";
export const BOTON_SI_LLEGO = "Sí, llegó";
export const ENLACE_SEGUIMIENTO = "Ver correo de seguimiento";
export const RUTA_SEGUIMIENTO = "/abastin#t-seguimiento";
/** Cuántas preguntas caben en la tarjeta de Inicio; el resto se ve en cada OC. */
export const MAX_EN_INICIO = 5;

export function textoAlertaFija(dias: number): string {
  return `Pedido sin confirmar hace ${dias} ${dias === 1 ? "día" : "días"}`;
}

/** El botón que confirma: «Sí, llegó» cuando Abasto ya cree que llegó (recepción inferida), «Llegó completo» si no. */
export function botonConfirmar(tipo: PreguntaRecepcion["tipo"]): string {
  return tipo === "confirmar_inferida" ? BOTON_SI_LLEGO : BOTON_COMPLETO;
}

/** La sección del detalle de la OC donde la persona escribe lo que llegó o la fecha nueva. */
export function rutaPregunta(ordenId: string): string {
  return `/ordenes/${ordenId}#pregunta-recepcion`;
}
