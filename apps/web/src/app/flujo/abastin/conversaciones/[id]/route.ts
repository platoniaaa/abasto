import { llamarApi } from "../../../../../lib/api";

const UUID = /^[0-9a-f-]{36}$/i;

/** Los mensajes de una conversación propia. */
export async function GET(_peticion: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!UUID.test(id)) return Response.json({ error: { mensaje: "No encontrado." } }, { status: 404 });
  const r = await llamarApi<unknown>(`/api/v1/abastin/conversaciones/${id}`);
  if (r.ok) return Response.json(r.datos);
  return Response.json({ error: { mensaje: r.error.mensaje } }, { status: r.estado });
}
