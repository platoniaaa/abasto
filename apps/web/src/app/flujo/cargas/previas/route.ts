import { llamarApiCruda } from "../../../../lib/flujo";

import { reenviar } from "./reenviar";

/** Declara un archivo para la carga en dos pasos: el cuerpo es `{ tipo, nombre_archivo, tamano_bytes }`. */
export async function POST(peticion: Request) {
  return reenviar(await llamarApiCruda("cargas/previas", { metodo: "POST", cuerpo: await peticion.text(), tipo: "application/json" }));
}
