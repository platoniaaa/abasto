import { exigirOrigen } from "../../../lib/origen_flujo";
import { llamarApi } from "../../../lib/api";

/** Segundos de la función en Vercel (vale en Hobby). Si la pregunta tarda más, la API la termina igual y el panel la espera. */
export const maxDuration = 60;

/** La pregunta a Abastín pasa por el servidor: el token de la API no llega al navegador. */
export async function POST(peticion: Request) {
  const rechazo = exigirOrigen(peticion);
  if (rechazo) return rechazo;
  const r = await llamarApi<unknown>("/api/v1/abastin/mensajes", { metodo: "POST", cuerpo: await peticion.json() });
  if (r.ok) return Response.json(r.datos);
  return Response.json({ error: { mensaje: r.error.mensaje } }, { status: r.estado });
}
