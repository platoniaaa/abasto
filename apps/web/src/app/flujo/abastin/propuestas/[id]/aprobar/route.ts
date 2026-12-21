import { exigirOrigen } from "../../../../../../lib/origen_flujo";
import { llamarApi } from "../../../../../../lib/api";

/** El botón «Dale, aprobar y enviar» de la tarjeta del panel. La marca «dale» la pone este botón, nunca el modelo (05 RF-ABA-141). */
export async function POST(peticion: Request, { params }: { params: Promise<{ id: string }> }) {
  const rechazo = exigirOrigen(peticion);
  if (rechazo) return rechazo;
  const { id } = await params;
  // La revisión de la OC que mostraba la tarjeta: sin ella no se sabe qué monto vio la persona.
  const cuerpo = (await peticion.json().catch(() => null)) as { revision?: unknown } | null;
  const revision = cuerpo?.revision;
  if (typeof revision !== "number" || !Number.isSafeInteger(revision) || revision < 1) {
    return Response.json({ error: { mensaje: "Recarga la página para ver la orden de ahora y apruébala de nuevo." } }, { status: 422 });
  }
  const r = await llamarApi<unknown>(`/api/v1/abastin/propuestas/${id}/aprobar`, { metodo: "POST", cuerpo: { confirmacion: "dale" }, revision });
  if (r.ok) return Response.json(r.datos);
  return Response.json({ error: { mensaje: r.error.mensaje } }, { status: r.estado });
}
