/**
 * Anular una orden de compra (04 RF-COM-019; docs/superpowers/specs/2026-11-27-anular.md).
 *
 * La API decide y vuelve a comprobar todo (estado, recepciones, rol, quien la creó); aquí solo se elige qué mostrar. El aviso al
 * proveedor va únicamente si la persona marca la casilla: por omisión, no sale nada.
 */
import type { components } from "../api/esquema";

type Motivo = components["schemas"]["AnulacionEntrada"]["motivo"];

/** El catálogo de motivos de 04 §3.0 sin `TOLERANCIA`, que usa solo el sistema. `OTRO` pide texto. */
export const MOTIVOS_ANULACION: readonly { codigo: Motivo; texto: string }[] = [
  { codigo: "PROVEEDOR_NO_LA_TOMARA", texto: "El proveedor no tomará esta OC" },
  { codigo: "PROVEEDOR_SIN_STOCK", texto: "El proveedor no tiene stock" },
  { codigo: "PROVEEDOR_NO_ENTREGARA", texto: "El proveedor no lo va a entregar" },
  { codigo: "PRODUCTO_DESCONTINUADO", texto: "El producto se descontinuó" },
  { codigo: "YA_NO_SE_NECESITA", texto: "Ya no lo necesito" },
  { codigo: "ERROR_DE_DIGITACION", texto: "La OC tenía un error" },
  { codigo: "OTRO", texto: "Otro" },
];

const ANTES_DEL_ENVIO = new Set(["borrador", "por_aprobar", "aprobada"]);

export type SituacionOrden = {
  estado: string;
  conRecepciones: boolean;
  /** El proveedor marcó «despachado» en su enlace. */
  despachada: boolean;
  esAdministrador: boolean;
  puedeEditar: boolean;
  /** El proveedor tiene correo de pedidos. */
  conCorreo: boolean;
};

export type OpcionesAnulacion = {
  mostrar: boolean;
  /** Solo una OC enviada: el proveedor ya la recibió y se le puede avisar. */
  ofrecerAviso: boolean;
  avisoHabilitado: boolean;
  /** La ayuda de RF-COM-019.CA2. */
  advertenciaEnviada: boolean;
};

const NADA: OpcionesAnulacion = { mostrar: false, ofrecerAviso: false, avisoHabilitado: false, advertenciaEnviada: false };

export function opcionesDeAnulacion(s: SituacionOrden): OpcionesAnulacion {
  if (!s.puedeEditar || s.conRecepciones) return NADA;
  if (ANTES_DEL_ENVIO.has(s.estado)) return { ...NADA, mostrar: true };
  if (s.estado !== "enviada" || !s.esAdministrador || s.despachada) return NADA;
  return { mostrar: true, ofrecerAviso: true, avisoHabilitado: s.conCorreo, advertenciaEnviada: true };
}

export function cuerpoAnulacion(datos: FormData): components["schemas"]["AnulacionEntrada"] {
  const texto = String(datos.get("motivo_texto") ?? "").trim();
  return {
    motivo: String(datos.get("motivo") ?? "") as Motivo,
    motivo_texto: texto || null,
    avisar_proveedor: datos.get("avisar_proveedor") === "si",
  };
}
