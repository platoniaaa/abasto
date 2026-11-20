import { llamarBaja } from "../../../../../lib/correo_baja";

/** `List-Unsubscribe-Post: List-Unsubscribe=One-Click` (RFC 8058): el cliente de correo hace POST sin sesión ni CSRF. */
export async function POST(peticion: Request): Promise<Response> {
  const token = new URL(peticion.url).searchParams.get("token") ?? "";
  const r = await llamarBaja("aplicar", token);
  return new Response(r.ok ? r.mensaje : r.mensaje, {
    status: r.ok ? 200 : 400,
    headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
  });
}

/** Un GET al enlace de un clic (alguien lo abrió en el navegador) lleva a la página que pide confirmar. */
export function GET(peticion: Request): Response {
  const url = new URL(peticion.url);
  return Response.redirect(new URL(`/correo/baja?token=${encodeURIComponent(url.searchParams.get("token") ?? "")}`, url), 303);
}
