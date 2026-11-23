import { exigirOrigen } from "../../../../../lib/origen_flujo";
import { llamarApiCruda } from "../../../../../lib/flujo";

import { reenviar } from "../reenviar";

const ID = "[0-9a-f-]{36}";
const ACCIONES = new RegExp(`^${ID}/(analizar|confirmar|descartar)$`);
const PARTE = new RegExp(`^${ID}/partes/[0-9]{1,3}$`);
const ESTADO = new RegExp(`^${ID}$`);

type Params = { params: Promise<{ ruta: string[] }> };

const camino = async ({ params }: Params) => (await params).ruta.join("/");

/** Estado, avance y análisis de una carga. */
export async function GET(_: Request, contexto: Params) {
  const ruta = await camino(contexto);
  if (!ESTADO.test(ruta)) return new Response(null, { status: 404 });
  return reenviar(await llamarApiCruda(`cargas/previas/${ruta}`));
}

/** Analizar, confirmar o descartar: el cuerpo son las opciones revisadas (hoja, encabezado, mapeo y fusiones). */
export async function POST(peticion: Request, contexto: Params) {
  const rechazo = exigirOrigen(peticion);
  if (rechazo) return rechazo;
  const ruta = await camino(contexto);
  if (PARTE.test(ruta)) return parte(peticion, ruta);
  if (!ACCIONES.test(ruta)) return new Response(null, { status: 404 });
  const cuerpo = await peticion.text();
  return reenviar(await llamarApiCruda(`cargas/previas/${ruta}`, { metodo: "POST", cuerpo: cuerpo || "{}", tipo: "application/json" }));
}

/** Una parte del archivo (hasta 1 MB): el cuerpo son los bytes. */
async function parte(peticion: Request, ruta: string) {
  return reenviar(await llamarApiCruda(`cargas/previas/${ruta}`, { metodo: "POST", cuerpo: await peticion.arrayBuffer(), tipo: "application/octet-stream" }));
}
