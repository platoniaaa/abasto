import { exigirOrigen } from "../../../../lib/origen_flujo";
import { llamarApiCruda } from "../../../../lib/flujo";

const TIPOS = ["proveedores", "productos", "ventas", "stock"];

/** Sube una planilla: el cuerpo es el archivo. */
export async function POST(peticion: Request, { params }: { params: Promise<{ tipo: string }> }) {
  const rechazo = exigirOrigen(peticion);
  if (rechazo) return rechazo;
  const { tipo } = await params;
  if (!TIPOS.includes(tipo)) return new Response(null, { status: 404 });
  const respuesta = await llamarApiCruda(`cargas/${tipo}`, { metodo: "POST", cuerpo: await peticion.arrayBuffer() });
  if (respuesta === null) return Response.json({ error: { mensaje: "Tu sesión terminó. Vuelve a entrar." } }, { status: 401 });
  return new Response(await respuesta.text(), { status: respuesta.status, headers: { "Content-Type": "application/json" } });
}
