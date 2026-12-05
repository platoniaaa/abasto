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

async function mensajeDeError(respuesta: Response): Promise<string> {
  try {
    const cuerpo = (await respuesta.json()) as { error?: { mensaje?: unknown } };
    if (typeof cuerpo.error?.mensaje === "string" && cuerpo.error.mensaje) return cuerpo.error.mensaje.slice(0, 300);
  } catch {
    // Sin cuerpo JSON: va el texto general.
  }
  return "No se pudo armar el archivo. Revisa los filtros e inténtalo de nuevo.";
}

/** Baja una plantilla, una orden o un documento de traslado: la API exige el token, que no sale del servidor. */
export async function GET(req: Request, { params }: { params: Promise<{ ruta: string[] }> }) {
  const ruta = (await params).ruta.join("/");
  if (!PERMITIDAS.some((p) => p.test(ruta))) return new Response(null, { status: 404 });
  const respuesta = await llamarApiCruda(ruta + parametrosPermitidos(ruta, req.url));
  if (respuesta === null) return new Response(null, { status: 401 });
  if (!respuesta.ok) {
    // La descarga de varias OC vuelve a su formulario con lo que dijo la API (rango muy largo, sin órdenes, etc.).
    if (ruta === LOTE && respuesta.status !== 401) {
      const error = encodeURIComponent(await mensajeDeError(respuesta));
      return new Response(null, { status: 303, headers: { Location: `/ordenes/descargar?error=${error}` } });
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
