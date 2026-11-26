import { exigirOrigen } from "../../../../lib/origen_flujo";
import { llamarApi } from "../../../../lib/api";

type Cuerpo = { revision?: unknown; cambios?: unknown };

/** «Guardar» de la tarjeta «Esto voy a guardar» de Abastín (confianza T3): lo aprieta la persona; el origen lo fija este botón. */
export async function POST(peticion: Request, { params }: { params: Promise<{ id: string }> }) {
  const rechazo = exigirOrigen(peticion);
  if (rechazo) return rechazo;
  const { id } = await params;
  const { revision, cambios } = ((await peticion.json().catch(() => ({}))) ?? {}) as Cuerpo;
  if (typeof revision !== "number" || typeof cambios !== "object" || cambios === null || Array.isArray(cambios)) {
    return Response.json({ error: { mensaje: "Faltan los datos de la tarjeta." } }, { status: 422 });
  }
  const cuerpo = { ...(cambios as Record<string, unknown>), origen: "abastin_confirmado" };
  const r = await llamarApi<unknown>(`/api/v1/proveedores/${id}`, { metodo: "PATCH", cuerpo, revision });
  if (r.ok) return Response.json({ mensaje: "Listo, quedó guardado en la ficha del proveedor." });
  return Response.json({ error: { mensaje: r.error.mensaje } }, { status: r.estado });
}
