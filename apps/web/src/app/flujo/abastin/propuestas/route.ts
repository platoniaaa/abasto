import { llamarApi } from "../../../../lib/api";

/** La bandeja «Abastín te trae» para el panel de Abastín; pasa por el servidor para que el token de la API no llegue al navegador. */
export async function GET() {
  const r = await llamarApi<unknown>("/api/v1/abastin/propuestas");
  if (r.ok) return Response.json(r.datos);
  return Response.json({ error: { mensaje: r.error.mensaje } }, { status: r.estado });
}
