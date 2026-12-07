// La pregunta diaria «¿Llegó el pedido?» (04 RF-COM-035): sus tipos y textos, compartidos por Inicio, el detalle de la OC y la
// tarjeta del chat. Las cantidades y las fechas las decide la persona; la API registra la recepción con su servicio de siempre.
import type { components } from "../api/esquema";

export type PreguntaRecepcion = components["schemas"]["PreguntaRecepcionSalida"];
export type RespuestaRecepcion = components["schemas"]["RespuestaRecepcionSalida"];
export type TarjetaRecepcion = components["schemas"]["PreguntaRecepcionTarjeta"];

export const TITULO_RECEPCION = "¿Llegaron tus pedidos?";
/** El grupo de Órdenes con las OC que tienen la pregunta de hoy (las que no caben en Inicio se encuentran ahí). */
export const TITULO_POR_CONFIRMAR = "Confirma si llegaron";
/** El ancla de ese grupo en Órdenes: «los ves en Órdenes» lleva directo a él. */
export const ANCLA_POR_CONFIRMAR = "por-confirmar";
export const RUTA_POR_CONFIRMAR = `/ordenes#${ANCLA_POR_CONFIRMAR}`;
export const BAJADA_RECEPCION = "Confirma lo que llegó para que tu stock en camino quede al día.";
export const BOTON_COMPLETO = "Llegó completo";
export const BOTON_PARCIAL = "Llegó parcial";
export const BOTON_NO_LLEGO = "No ha llegado";
export const BOTON_SI_LLEGO = "Sí, llegó";
/** Junto a «Llegó completo»: el día en que llegó, por defecto hoy. La recepción queda con esa fecha (mide el plazo del proveedor). */
export const ETIQUETA_LLEGO_EL = "Llegó el";
export const ENLACE_SEGUIMIENTO = "Ver correo de seguimiento";
export const RUTA_SEGUIMIENTO = "/abastin#t-seguimiento";
/** Cuántas preguntas caben en la tarjeta de Inicio; el resto se ve en cada OC. */
export const MAX_EN_INICIO = 5;

/** El rótulo de una línea por llegar: con a quién va cuando no es reposición, porque un producto puede venir dos veces en la OC
 * (para reposición y para un cliente o una sucursal, 04 RF-COM-036 y RF-COM-037) y cada línea se recibe por separado. */
export function nombreLinea(l: { codigo?: string | null; descripcion?: string | null; tipo_linea?: string | null }): string {
  const base = [l.codigo, l.descripcion].filter(Boolean).join(" ");
  if (l.tipo_linea === "calzada") return `${base} (para clientes)`;
  if (l.tipo_linea === "pedido_sucursal") return `${base} (para sucursal)`;
  return base;
}

/** Hoy en Santiago, como AAAA-MM-DD (el valor de un `<input type="date">`). */
export function hoySantiago(): string {
  return new Date().toLocaleDateString("sv-SE", { timeZone: "America/Santiago" });
}

/** Mañana en Santiago: la fecha nueva de «No ha llegado» tiene que ser posterior a hoy. */
export function mananaSantiago(ahora: number = Date.now()): string {
  // Un día de calendario, no 24 horas: el día del cambio de hora en Chile dura 23 o 25.
  const [anio, mes, dia] = new Date(ahora).toLocaleDateString("sv-SE", { timeZone: "America/Santiago" }).split("-").map(Number);
  return new Date(Date.UTC(anio, mes - 1, dia + 1)).toISOString().slice(0, 10);
}

export function textoAlertaFija(dias: number): string {
  return `Pedido sin confirmar hace ${dias} ${dias === 1 ? "día" : "días"}`;
}

/** El botón que confirma: «Sí, llegó» cuando Abasto ya cree que llegó (recepción inferida), «Llegó completo» si no. */
export function botonConfirmar(tipo: PreguntaRecepcion["tipo"]): string {
  return tipo === "confirmar_inferida" ? BOTON_SI_LLEGO : BOTON_COMPLETO;
}

/** La sección del detalle de la OC donde la persona escribe lo que llegó o la fecha nueva. */
/** El nombre accesible de un botón que se repite en cada pedido de la tarjeta de Inicio: el texto visible, y después de qué
 * pedido es (número de OC y proveedor), para que un lector de pantalla no lea cinco «Llegó completo» iguales. */
export function etiquetaDePedido(accion: string, p: Pick<PreguntaRecepcion, "numero" | "proveedor">): string {
  return `${accion}: pedido N.º ${p.numero} de ${p.proveedor}`;
}

export function rutaPregunta(ordenId: string): string {
  return `/ordenes/${ordenId}#pregunta-recepcion`;
}
