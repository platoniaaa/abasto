import { confirmarIdentidad, TEXTO_SIN_SESION } from "../../../../lib/auth/confirmar";
import { obtenerAuth } from "../../../../lib/auth/servidor";
import { llamarApiCruda } from "../../../../lib/flujo";
import { PLAZO_TOTAL_MS } from "../../../../lib/plazo";
import { exigirOrigen } from "../../../../lib/origen_flujo";

/** El valor seguro en el plan Hobby de Vercel. Incluye la descarga: si no alcanza, el navegador la muestra incompleta. */
export const maxDuration = 60;
export const dynamic = "force-dynamic";

const DESTINOS = ["/configuracion/datos", "/empresa-por-eliminar", "/descargar-datos"];
const TEXTO_FALLA = "No pudimos generar el archivo. Intenta de nuevo; si se repite, escríbenos.";
const TEXTO_PLAZO = "El archivo no alcanzó a generarse a tiempo. Intenta de nuevo en un minuto; si se repite, escríbenos.";

/** Confirma la identidad y entrega el ZIP de la empresa tal como llega de la API, sin juntarlo en memoria. */
export async function POST(peticion: Request): Promise<Response> {
  const corte = new AbortController();
  const reloj = setTimeout(() => corte.abort(), PLAZO_TOTAL_MS);
  try {
    return await entregar(peticion, corte.signal);
  } finally {
    clearTimeout(reloj); // con los encabezados recibidos, el plazo no corta la descarga
  }
}

async function entregar(peticion: Request, senal: AbortSignal): Promise<Response> {
  const rechazo = exigirOrigen(peticion);
  if (rechazo) return rechazo;
  const datos = await peticion.formData();
  const pedido = String(datos.get("volver") ?? "");
  const destino = DESTINOS.includes(pedido) ? pedido : DESTINOS[0];
  const conError = (mensaje: string) =>
    new Response(null, {
      status: 303,
      headers: { Location: `${obtenerAuth().config.urlWeb}${destino}?error=${encodeURIComponent(mensaje)}`, "Cache-Control": "no-store" },
    });
  const error = await confirmarIdentidad(datos);
  if (error !== null) return conError(error);
  let respuesta: Response | null;
  try {
    respuesta = await llamarApiCruda("empresa/exportar", { metodo: "POST", senal });
  } catch {
    return conError(senal.aborted ? TEXTO_PLAZO : TEXTO_FALLA);
  }
  if (respuesta === null) return conError(TEXTO_SIN_SESION);
  if (!respuesta.ok) {
    const cuerpo = (await respuesta.json().catch(() => null)) as { error?: { mensaje?: string } } | null;
    return conError(cuerpo?.error?.mensaje ?? TEXTO_FALLA);
  }
  const cabeceras = new Headers({
    "Content-Type": "application/zip",
    "Content-Disposition": respuesta.headers.get("Content-Disposition") ?? "attachment",
    "Cache-Control": "no-store",
  });
  const largo = respuesta.headers.get("Content-Length");
  if (largo) cabeceras.set("Content-Length", largo);
  return new Response(respuesta.body, { headers: cabeceras });
}
