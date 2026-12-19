// «Abasto como compañero» (05 RF-ABA-150 a 153): los textos y tipos de las preguntas por orden, del encargado de compras y del
// canal de cada persona. Los números (monto, productos, días) vienen de la API, que los saca del motor; aquí solo hay palabras.

export type RespuestaPregunta = "dale" | "ajustar" | "ahora_no";

export type Pregunta = {
  pregunta_id: string;
  orden_id: string;
  /** La revisión de la orden que se muestra: vuelve con la respuesta. */
  revision: number;
  numero: number;
  proveedor: string;
  monto_clp: number;
  productos: number;
  /** «¿Envío la orden a X por $Y (n productos)?», armado con plantilla en la API. */
  texto: string;
  dias_esperando: number;
  /** Falso para un Comprador: su «dale» solo pide el visto bueno de un Administrador. */
  puede_aprobar: boolean;
  /** Falso si «dale» no la manda al proveedor (plan sin envío o proveedor con portal): solo la aprueba. */
  envia?: boolean;
};

export const BOTON_DALE = "Dale, envíala";
export const BOTON_DALE_SIN_ENVIO = "Dale, apruébala";
export const BOTON_DALE_COMPRADOR = "Dale, pídele el visto bueno a un Administrador";
export const BOTON_AJUSTAR = "Quiero ajustarla";
export const BOTON_AHORA_NO = "Ahora no";
export const CAMPO_ALGO_MAS = "¿Algo más? (opcional)";
export const BOTON_LISTO = "Listo";
export const TEXTO_SIN_PREGUNTAS = "No tengo órdenes esperando tu respuesta.";
export const CIERRE = "Nada sale al proveedor sin tu «dale».";

/** El botón «Dale» dice lo que pasa de verdad: envía, solo aprueba (Gratis o portal) o pide el visto bueno (Comprador). */
export function botonDale(p: Pick<Pregunta, "puede_aprobar" | "envia">): string {
  if (!p.puede_aprobar) return BOTON_DALE_COMPRADOR;
  return p.envia === false ? BOTON_DALE_SIN_ENVIO : BOTON_DALE;
}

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

/** Sin elección propia rige el canal de la empresa: la persona lo ve, pero no queda marcado como si lo hubiera elegido. */
export function textoCanalDeEmpresa(canal: CanalPersona): string {
  return `Hoy rige el de la empresa: ${NOMBRE_CANAL[canal]}. Elige uno para que sea el tuyo.`;
}

export const TEXTO_ELIGE_CANAL = "Elige dónde quieres que te hable Abasto.";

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
