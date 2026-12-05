import { randomUUID } from "node:crypto";

import { llamarApi } from "../../../../../lib/api";
import { exigirOrigen } from "../../../../../lib/origen_flujo";
import type { RespuestaRecepcion } from "../../../../../lib/recepcion";

type Cuerpo = {
  revision?: unknown;
  respuesta?: unknown;
  clave?: unknown;
  fecha_recepcion?: unknown;
  fecha_nueva?: unknown;
  lineas?: unknown;
};
type Linea = { linea_id: string; cantidad: string };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const FECHA = /^\d{4}-\d{2}-\d{2}$/;
const CANTIDAD = /^\d+([.,]\d+)?$/;
const RESPUESTAS = new Set(["completo", "parcial", "no_llego"]);
const MAX_LINEAS = 2000;

const esFecha = (valor: unknown): valor is string => typeof valor === "string" && FECHA.test(valor);
const esLinea = (valor: unknown): valor is Linea => {
  const l = valor as Partial<Linea> | null;
  return !!l && typeof l.linea_id === "string" && UUID.test(l.linea_id) && typeof l.cantidad === "string" && CANTIDAD.test(l.cantidad);
};

/** Arma el cuerpo de la API desde lo que mandó la tarjeta, o `null` si no calza: la fecha de recepción solo con «Llegó completo» o
 * «Llegó parcial», las cantidades solo con «Llegó parcial» y la fecha nueva solo con «No ha llegado». Lo demás lo valida la API. */
function cuerpoApi(c: Cuerpo): Record<string, unknown> | null {
  const { respuesta, fecha_recepcion, fecha_nueva, lineas } = c;
  if (typeof respuesta !== "string" || !RESPUESTAS.has(respuesta)) return null;
  const cuerpo: Record<string, unknown> = { respuesta, canal: "chat" };
  if (fecha_recepcion !== undefined) {
    if (respuesta === "no_llego" || !esFecha(fecha_recepcion)) return null;
    cuerpo.fecha_recepcion = fecha_recepcion;
  }
  if (fecha_nueva !== undefined) {
    if (respuesta !== "no_llego" || !esFecha(fecha_nueva)) return null;
    cuerpo.fecha_nueva = fecha_nueva;
  }
  if (lineas !== undefined) {
    if (respuesta !== "parcial" || !Array.isArray(lineas) || lineas.length > MAX_LINEAS || !lineas.every(esLinea)) return null;
    cuerpo.lineas = lineas.map((l) => ({ linea_id: l.linea_id, cantidad: l.cantidad.replace(",", ".") }));
  } else if (respuesta === "parcial") {
    cuerpo.lineas = [];
  }
  return cuerpo;
}

/** Las respuestas de la tarjeta «¿Llegó el pedido?» del chat (04 RF-COM-035): las da la persona en la tarjeta, nunca el modelo.
 * La clave de idempotencia la fija la tarjeta, así un reintento no registra dos veces; la revisión es la que mostró la tarjeta. */
export async function POST(peticion: Request, { params }: { params: Promise<{ id: string }> }) {
  const rechazo = exigirOrigen(peticion);
  if (rechazo) return rechazo;
  const { id } = await params;
  // El id va pegado a la dirección de la API: tiene que ser un UUID, no un camino ni una consulta.
  if (!UUID.test(id)) return Response.json({ error: { mensaje: "No encontré esa orden." } }, { status: 404 });
  const datos = ((await peticion.json().catch(() => ({}))) ?? {}) as Cuerpo;
  const cuerpo = cuerpoApi(datos);
  if (typeof datos.revision !== "number" || cuerpo === null) {
    return Response.json({ error: { mensaje: "Faltan los datos de la tarjeta." } }, { status: 422 });
  }
  const r = await llamarApi<RespuestaRecepcion>(`/api/v1/ordenes/${id}/pregunta-recepcion`, {
    metodo: "POST",
    cuerpo,
    revision: datos.revision,
    idempotencia: typeof datos.clave === "string" && UUID.test(datos.clave) ? datos.clave : randomUUID(),
  });
  if (r.ok) return Response.json(r.datos);
  return Response.json({ error: { mensaje: r.error.mensaje } }, { status: r.estado });
}
