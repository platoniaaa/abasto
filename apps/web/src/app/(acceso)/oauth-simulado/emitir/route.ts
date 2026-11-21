// Solo local con ABASTO_OAUTH_SIMULADO=1: emite el código firmado del proveedor simulado y vuelve a Better Auth. Valida otra vez todo
// lo que trae la consulta; la URI de retorno solo puede ser la de la propia web (sin redirección abierta).
import { CAMPOS_AUTORIZACION, emitirCodigo, validarAutorizacion } from "../../../../lib/auth/oauth_simulado";
import { obtenerAuth } from "../../../../lib/auth/servidor";

export const dynamic = "force-dynamic";

export async function GET(peticion: Request): Promise<Response> {
  const { config } = obtenerAuth();
  const q = new URL(peticion.url).searchParams;
  const consulta = Object.fromEntries(CAMPOS_AUTORIZACION.map((c) => [c, q.get(c) ?? undefined]));
  const solicitud = validarAutorizacion(config, consulta);
  const correo = (q.get("correo") ?? "").trim().toLowerCase();
  if (!solicitud || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(correo)) return new Response("No encontrado", { status: 404 });
  const destino = emitirCodigo(config, solicitud, { correo, nombre: q.get("nombre") ?? "", verificado: q.get("verificado") === "si" });
  return new Response(null, { status: 302, headers: { Location: destino, "Cache-Control": "no-store" } });
}
