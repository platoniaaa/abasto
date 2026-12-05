// «Abasto como compañero» (05 RF-ABA-150 a 153): los textos y tipos de las preguntas por orden, del encargado de compras y del
// canal de cada persona. Los números (monto, productos, días) vienen de la API, que los saca del motor; aquí solo hay palabras.

export type RespuestaPregunta = "dale" | "ajustar" | "ahora_no";

export type Pregunta = {
  pregunta_id: string;
  orden_id: string;
  numero: number;
  proveedor: string;
  monto_clp: number;
  productos: number;
  /** «¿Envío la orden a X por $Y (n productos)?», armado con plantilla en la API. */
  texto: string;
  dias_esperando: number;
  /** Falso para un Comprador: su «dale» solo pide el visto bueno de un Administrador. */
  puede_aprobar: boolean;
};

export const BOTON_DALE = "Dale, envíala";
export const BOTON_DALE_COMPRADOR = "Dale, pídele el visto bueno a un Administrador";
export const BOTON_AJUSTAR = "Quiero ajustarla";
export const BOTON_AHORA_NO = "Ahora no";
export const CAMPO_ALGO_MAS = "¿Algo más? (opcional)";
export const BOTON_LISTO = "Listo";
export const TEXTO_SIN_PREGUNTAS = "No tengo órdenes esperando tu respuesta.";
export const CIERRE = "Nada sale al proveedor sin tu «dale».";

export const MOTIVOS: { valor: "sin_plata" | "pedido_por_fuera" | "espero_precio" | "otro"; texto: string }[] = [
  { valor: "sin_plata", texto: "No hay plata por ahora" },
  { valor: "pedido_por_fuera", texto: "Ya lo pedí por fuera" },
  { valor: "espero_precio", texto: "Estoy esperando precio" },
  { valor: "otro", texto: "Otro motivo" },
];

export function encabezadoPreguntas(n: number): string {
  return n === 1 ? "Tengo una orden lista para tu respuesta:" : `Tengo ${n} órdenes listas para tu respuesta:`;
}

export type CanalPersona = "app" | "correo" | "whatsapp" | "teams";

export const NOMBRE_CANAL: Record<CanalPersona, string> = {
  app: "Solo en la app",
  correo: "Correo",
  whatsapp: "WhatsApp",
  teams: "Teams",
};

export type MiCanal = {
  canal: CanalPersona;
  elegido: CanalPersona | null;
  opciones: { canal: CanalPersona; disponible: boolean; motivo: string | null }[];
  revision: number;
};

export type Encargado = {
  principal: { id: string; nombre: string } | null;
  reemplazo: { id: string; nombre: string } | null;
  por_defecto: boolean;
  candidatos: { id: string; nombre: string; rol: "administrador" | "comprador" }[];
  revision: number;
};

export const AYUDA_ENCARGADO =
  "Abasto le habla primero a esta persona: el mensaje de la mañana, las órdenes listas para enviar y los atrasos. Si no responde en el día, al día siguiente también le escribe al reemplazo.";
export const NOTA_POR_DEFECTO = "Por ahora es quien creó la empresa.";
