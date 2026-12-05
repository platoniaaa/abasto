import { type CodigoError, esCodigoError } from "../../../(app)/ordenes/descargar/errores";
import { llamarApiCruda } from "../../../../lib/flujo";

const PERMITIDAS = [
  /^cargas\/plantillas\/(productos|proveedores|ventas|stock)$/,
  /^ordenes\/[0-9a-f-]{36}\/(excel|pdf|csv)$/,
  /^ordenes\/[0-9a-f-]{36}\/sistema$/,
  /^ordenes\/sistema$/,
  /^traslados\/[0-9a-f-]{36}\/pdf$/,
];
const CON_PARAMETROS = /^ordenes\/([0-9a-f-]{36}\/)?sistema$/;
const LOTE = "ordenes/sistema";
const UNA_OC = /^ordenes\/([0-9a-f-]{36})\/sistema$/;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const FECHA = /^\d{4}-\d{2}-\d{2}$/;
/** Los únicos parámetros que se reenvían, y solo a las OC «para tu sistema» (una o varias), con un valor válido. */
const PARAMETROS: Record<string, (valor: string) => boolean> = {
  formato: (v) => v === "csv" || v === "xlsx" || v === "json",
  desde: (v) => FECHA.test(v),
  hasta: (v) => FECHA.test(v),
  sucursal_id: (v) => UUID.test(v),
  proveedor_id: (v) => UUID.test(v),
};

function parametrosPermitidos(ruta: string, url: string): string {
  if (!CON_PARAMETROS.test(ruta)) return "";
  const entrada = new URL(url).searchParams;
  const salida = new URLSearchParams();
  for (const [nombre, valido] of Object.entries(PARAMETROS)) {
    const valor = entrada.get(nombre);
    if (valor && valido(valor)) salida.set(nombre, valor);
  }
  const texto = salida.toString();
  return texto ? `?${texto}` : "";
}

/** El código del error para el formulario: el `detalle.motivo` que manda la API, si es uno de los conocidos; nunca su texto libre. */
async function codigoDeError(respuesta: Response): Promise<CodigoError> {
  try {
    const cuerpo = (await respuesta.json()) as { error?: { detalle?: { motivo?: unknown } | null } };
    const motivo = cuerpo.error?.detalle?.motivo;
    if (esCodigoError(motivo)) return motivo;
  } catch {
    // Sin cuerpo JSON: va el código del estado o el aviso general.
  }
  if (respuesta.status === 429) return "limite";
  if (respuesta.status === 403) return "sin_permiso";
  if (respuesta.status === 404) return "no_encontrada";
  return "general";
}

/** Baja una plantilla, una orden o un documento de traslado: la API exige el token, que no sale del servidor. */
export async function GET(req: Request, { params }: { params: Promise<{ ruta: string[] }> }) {
  const ruta = (await params).ruta.join("/");
  if (!PERMITIDAS.some((p) => p.test(ruta))) return new Response(null, { status: 404 });
  const respuesta = await llamarApiCruda(ruta + parametrosPermitidos(ruta, req.url));
  if (respuesta === null) return new Response(null, { status: 401 });
  if (!respuesta.ok) {
    // La descarga de varias OC vuelve a su formulario con el código de lo que pasó (rango muy largo, sin órdenes, etc.).
    if (ruta === LOTE && respuesta.status !== 401) {
      const error = await codigoDeError(respuesta);
      return new Response(null, { status: 303, headers: { Location: `/ordenes/descargar?error=${error}` } });
    }
    // La de una sola OC vuelve a su orden con el código de lo que pasó, no a una página en blanco.
    const una = UNA_OC.exec(ruta);
    if (una && respuesta.status !== 401) {
      const error = await codigoDeError(respuesta);
      return new Response(null, { status: 303, headers: { Location: `/ordenes/${una[1]}?descarga=${error}` } });
    }
    return new Response(null, { status: respuesta.status });
  }
  const cabeceras: Record<string, string> = {
    "Content-Type": respuesta.headers.get("Content-Type") ?? "application/octet-stream",
    "Content-Disposition": respuesta.headers.get("Content-Disposition") ?? "attachment",
  };
  const cache = respuesta.headers.get("Cache-Control");
  if (cache) cabeceras["Cache-Control"] = cache;
  return new Response(respuesta.body, { headers: cabeceras });
}
