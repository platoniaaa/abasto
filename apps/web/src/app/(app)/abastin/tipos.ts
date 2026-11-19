// Lo que devuelve la API del comprador digital (05 §3.15). Los números vienen del motor y de la base: la web solo los muestra.

export type LineaPropuesta = {
  id: string;
  revision: number;
  codigo: string;
  descripcion: string;
  cantidad: number;
  cantidad_sugerida: number | null;
  costo_unitario_clp: number;
  monto_linea_clp: number;
  motivo_cambio: string | null;
  motivo_texto: string | null;
  riesgo_de_quiebre: boolean;
  dias_para_agotar: number | null;
  explicacion: string[];
};

export type Propuesta = {
  id: string;
  revision: number;
  numero: number;
  estado: "borrador" | "por_aprobar" | "aprobada";
  proveedor_id: string;
  proveedor: string;
  sucursal: string;
  monto_total_clp: number;
  correo_pedidos: string | null;
  correo_estado: string | null;
  creado_en: string;
  canal_pedido: CanalPedido;
  lineas: LineaPropuesta[];
};

export type CanalPedido = "correo" | "whatsapp" | "portal";

/** Lo que el proveedor marcó en su enlace (confirmó la fecha o despachó): el aviso del canal «app». */
export type Novedad = {
  id: string;
  numero: number;
  proveedor: string;
  estado_proveedor: "confirmada" | "en_camino";
  fecha_entrega: string | null;
  confirmada_en: string | null;
  despachada_en: string | null;
};

export type Seguimiento = {
  id: string;
  numero: number;
  tipo: "atrasada" | "llega_hoy";
  proveedor: string;
  sucursal: string;
  fecha_envio: string | null;
  fecha_esperada: string | null;
  correo_pedidos: string | null;
  seguimiento_enviado_en: string | null;
  pendiente: string;
  asunto: string | null;
  texto: string | null;
};

export type Configuracion = { hora: number | null; ultima_en: string | null };

export type Bandeja = { resumen: string; propuestas: Propuesta[]; seguimiento: Seguimiento[]; configuracion: Configuracion; novedades: Novedad[] };

export type Actividad = {
  desde: string;
  configuracion: Configuracion;
  totales: { propuestas: number; aprobadas: number; enviadas: number; descartadas: number; esperando: number; gasto_clp: number };
  ordenes: {
    id: string;
    numero: number;
    estado: string;
    proveedor: string;
    monto_total_clp: number;
    creado_en: string;
    aprobada_en: string | null;
    enviada_en: string | null;
    aprobada_por: string | null;
    motivo_rechazo: string | null;
    correo_estado: string | null;
    es_atrasada: boolean;
  }[];
};

export type Envio = {
  estado: "en_cola" | "falta_correo" | "whatsapp" | "falta_whatsapp" | "portal" | "falta_portal" | "portal_no_disponible";
  numero: number;
  mensaje: string;
};

export const esperaAprobacion = (p: Propuesta) => p.estado === "borrador" || p.estado === "por_aprobar";

export const fechaCl = (iso: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("-") : "—");

export const fechaHoraCl = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleString("es-CL", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "America/Santiago" })
    : "nunca";
