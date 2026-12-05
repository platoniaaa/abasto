import { randomUUID } from "node:crypto";

import { llamarApi } from "../../../../../lib/api";
import { exigirOrigen } from "../../../../../lib/origen_flujo";
import type { RespuestaRecepcion } from "../../../../../lib/recepcion";

type Cuerpo = { revision?: unknown; respuesta?: unknown; clave?: unknown };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
/** Desde el chat solo se responde sin cantidades ni fecha: «Llegó parcial» y la fecha nueva se escriben en el detalle de la OC. */
const DESDE_EL_CHAT = new Set(["completo", "no_llego"]);

/** Los botones de la tarjeta «¿Llegó el pedido?» del chat (04 RF-COM-035): los aprieta la persona, nunca el modelo. La clave de
 * idempotencia la fija la tarjeta, así un reintento no registra dos veces; la revisión es la que mostró la tarjeta. */
export async function POST(peticion: Request, { params }: { params: Promise<{ id: string }> }) {
  const rechazo = exigirOrigen(peticion);
  if (rechazo) return rechazo;
  const { id } = await params;
  const { revision, respuesta, clave } = ((await peticion.json().catch(() => ({}))) ?? {}) as Cuerpo;
  if (typeof revision !== "number" || typeof respuesta !== "string" || !DESDE_EL_CHAT.has(respuesta)) {
    return Response.json({ error: { mensaje: "Faltan los datos de la tarjeta." } }, { status: 422 });
  }
  const r = await llamarApi<RespuestaRecepcion>(`/api/v1/ordenes/${id}/pregunta-recepcion`, {
    metodo: "POST",
    cuerpo: { respuesta, canal: "chat" },
    revision,
    idempotencia: typeof clave === "string" && UUID.test(clave) ? clave : randomUUID(),
  });
  if (r.ok) return Response.json(r.datos);
  return Response.json({ error: { mensaje: r.error.mensaje } }, { status: r.estado });
}
