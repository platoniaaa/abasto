import { llamarApiCruda } from "../../../../lib/flujo";

const PERMITIDAS = [
  /^cargas\/plantillas\/(productos|proveedores|ventas|stock)$/,
  /^ordenes\/[0-9a-f-]{36}\/(excel|pdf|csv)$/,
  /^traslados\/[0-9a-f-]{36}\/pdf$/,
];

/** Baja una plantilla, una orden o un documento de traslado: la API exige el token, que no sale del servidor. */
export async function GET(_: Request, { params }: { params: Promise<{ ruta: string[] }> }) {
  const ruta = (await params).ruta.join("/");
  if (!PERMITIDAS.some((p) => p.test(ruta))) return new Response(null, { status: 404 });
  const respuesta = await llamarApiCruda(ruta);
  if (respuesta === null) return new Response(null, { status: 401 });
  if (!respuesta.ok) return new Response(null, { status: respuesta.status });
  return new Response(respuesta.body, {
    headers: {
      "Content-Type": respuesta.headers.get("Content-Type") ?? "application/octet-stream",
      "Content-Disposition": respuesta.headers.get("Content-Disposition") ?? "attachment",
    },
  });
}
