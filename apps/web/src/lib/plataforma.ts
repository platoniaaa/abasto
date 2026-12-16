// Tipos y textos del panel del fundador (B2). Las cifras son conteos y fechas: el panel nunca recibe datos comerciales.

import { NOMBRE_PLAN } from "./planes";

export type EmpresaPanel = {
  id: string;
  nombre_fantasia: string;
  razon_social: string | null;
  rut: string | null;
  rut_repetido: boolean;
  estado: string;
  origen_alta: string;
  sistema_ventas: string | null;
  creado_en: string;
  ultima_actividad_en: string | null;
  eliminacion_programada_en: string | null;
  eliminacion_pedida_en: string | null;
  eliminacion_pedida_por_tipo: string | null;
  estado_antes_de_eliminar: string | null;
  revision: number;
  plan_codigo: string | null;
  /** Término de la antigua prueba, que ya no existe (25-11-2026): la API lo manda una versión más; la web no lo usa. */
  prueba_vence_en?: string | null;
  productos: number | null;
  limite_productos: number | null;
  sucursales_activas: number | null;
  limite_sucursales: number | null;
  usuarios: number | null;
  limite_usuarios: number | null;
  ultima_carga_aceptada_en: string | null;
  ultima_corrida_exitosa_en: string | null;
  ultima_corrida_fecha_datos: string | null;
  tiene_bodega_central: boolean | null;
  resumen_actualizado_en: string | null;
  alertas_abiertas: number;
  solicitud_plan_pago_estado: string | null;
  soporte_alcance: string | null;
  soporte_vence_en: string | null;
  sobre_limite: boolean;
  /** Pausa del correo de OC por rebotes o quejas (04 RF-COM-024.CA4); la quita el super-admin al reanudar. */
  correo_oc_pausado_en?: string | null;
};

/** Pidió otro plan mientras corre el que canceló: lo que queda sin usar y el descuento sugerido (spec 2026-12-16). */
export type CambioDePlan = { plan_actual: string; ultimo_dia: string; sube: boolean; dias: number; credito_clp: number | null; avisos: string[] };

export type SolicitudPanel = {
  id: string;
  /** El plan que eligió la empresa: `pago` (Premium), `corporativo` o `una_sucursal`. */
  plan_codigo: string;
  periodicidad: string;
  condiciones: { mensual_uf?: number | null; puesta_en_marcha_a_pagar_uf?: number; precio_acordado_clp?: number; transferencia_quitada_en?: string; cambio_de_plan?: { plan_anterior: string; dias: number; descuento_clp: number; saldo_a_favor_clp: number } } | null;
  cambio_de_plan?: CambioDePlan | null;
  transferencia_pendiente: boolean;
  /** Lo acordado al activar, fijo: lo que el cliente debe transferir. */
  transferencia_monto: string | null;
  transferencia_atrasada: boolean;
  transferencia_confirmar_antes_de: string | null;
  transferencia_confirmada_en: string | null;
  empresa_id: string;
  empresa: string;
  estado: string;
  origen: string;
  contacto_nombre: string;
  contacto_correo: string;
  contacto_telefono: string | null;
  sucursales_estimadas: number | null;
  fecha_llamada: string | null;
  notas_cliente: string | null;
  notas: string | null;
  creado_en: string;
  dias_en_estado: number;
  revision: number;
};

export type AccesoPanel = {
  id: string;
  empresa_id: string;
  estado: string;
  alcance: string;
  motivo: string;
  duracion_horas: number;
  vence_en: string | null;
  solicitud_vence_en: string | null;
  creado_en: string;
  vigente: boolean;
  revision: number;
};

export type PlanHistoria = {
  id: string;
  plan_codigo: string;
  plan_nombre: string;
  desde: string;
  hasta: string | null;
  vence_en: string | null;
  /** El cliente canceló: el último día de este plan (spec 2026-12-16). */
  ultimo_dia?: string | null;
  precio_acordado_clp: number | null;
  forma_cobro: string | null;
  limites_propios: Record<string, number>;
  motivo: string | null;
};

export type Ficha = {
  empresa: EmpresaPanel;
  administradores: { usuario_id: string; nombre: string | null; correo: string; ultimo_acceso_en: string | null }[];
  compradores: number;
  encargados: number;
  planes: PlanHistoria[];
  solicitudes: SolicitudPanel[];
  accesos_soporte: AccesoPanel[];
  alertas: { id: string; tipo: string; estado: string; abierta_en: string }[];
  integracion: { estado: string; notas: string | null; estado_cambiado_en: string; revision: number } | null;
  historia: { accion: string; entidad: string; instante: string; actor_tipo: string }[];
};

export const ESTADO_SOLICITUD: Record<string, string> = {
  solicitada: "Solicitada",
  llamada_agendada: "Llamada agendada",
  integrando: "Integrando",
  activo: "Activo",
  descartada: "Descartada",
  cancelada: "Cancelada por el cliente",
};
export const ESTADO_EMPRESA: Record<string, string> = { activa: "Activa", suspendida: "Suspendida", por_eliminar: "Por eliminar" };
export const ESTADO_INTEGRACION: Record<string, string> = { pendiente: "Pendiente", en_curso: "En curso", lista: "Lista" };
export const ESTADO_ACCESO: Record<string, string> = {
  solicitado: "Esperando a la empresa",
  autorizado: "Autorizado",
  rechazado: "Rechazado",
  revocado: "Revocado",
  vencido: "Vencido",
};
export const ALCANCE: Record<string, string> = { lectura: "Solo ver", lectura_escritura: "Ver y cambiar" };
export const SISTEMA_VENTAS: Record<string, string> = {
  bsale: "Bsale",
  defontana: "Defontana",
  nubox: "Nubox",
  laudus: "Laudus",
  softland: "Softland",
  random: "Random",
  manager: "Manager",
  odoo: "Odoo",
  otro: "Otro",
  solo_excel: "Solo Excel",
};
export const MOTIVO_DESCARTE: Record<string, string> = {
  no_responde: "No responde",
  no_califica: "No califica",
  precio: "Precio",
  prefiere_gratis: "Prefiere Gratis",
  otro: "Otro",
};
export const ACCION_HISTORIA: Record<string, string> = {
  "empresa.correo_oc_reanudado": "Reanudó el envío de OC por correo",
  "solicitud_plan.creada": "Registró una solicitud de plan Pago",
  "solicitud_plan.estado_cambiado": "Avanzó la solicitud de plan Pago",
  "plan_asignado.creado": "Activó un plan",
  "acceso_soporte.solicitado": "Pidió acceso de soporte",
  "acceso_soporte.revocado": "Terminó el acceso de soporte",
  "empresa.datos_actualizados": "Actualizó la integración",
  "empresa.borrado_programado": "Programó el borrado de la empresa",
  "empresa.borrado_cancelado": "Canceló el borrado de la empresa",
};

const ZONA = { timeZone: "America/Santiago" } as const;
export const fecha = (iso: string | null) => (iso ? new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString("es-CL", ZONA) : "—");
export const fechaHora = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString("es-CL", { ...ZONA, day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "—";
export function haceDias(iso: string | null): string {
  if (!iso) return "sin actividad";
  const dias = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000);
  return dias <= 0 ? "hoy" : dias === 1 ? "hace 1 día" : `hace ${dias} días`;
}
/** "hace 8 s", "hace 12 min", "hace 3 h" o "hace 2 días", contado desde `ahora`; "nunca" sin fecha. */
export function hace(iso: string | null | undefined, ahora: number = Date.now()): string {
  if (!iso) return "nunca";
  const segundos = Math.max(0, Math.round((ahora - new Date(iso).getTime()) / 1000));
  if (segundos < 60) return `hace ${segundos} s`;
  const minutos = Math.floor(segundos / 60);
  if (minutos < 60) return `hace ${minutos} min`;
  const horas = Math.floor(minutos / 60);
  if (horas < 48) return `hace ${horas} h`;
  return `hace ${Math.floor(horas / 24)} días`;
}
export const plan = (codigo: string | null) => NOMBRE_PLAN[codigo ?? "gratis"] ?? codigo ?? "Gratis";
