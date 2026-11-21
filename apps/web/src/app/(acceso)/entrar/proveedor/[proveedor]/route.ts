// «Continuar con Google» / «Continuar con Microsoft»: pide a Better Auth la URL del proveedor (con `state` y PKCE, que Better Auth
// guarda en su cookie firmada) y redirige allá. Es un GET de un enlace normal: una redirección a otro sitio tras un formulario
// chocaría con `form-action 'self'` de la política de seguridad. Las URL de vuelta son fijas e internas (sin redirección abierta).
import { obtenerAuth } from "../../../../../lib/auth/servidor";
import { llamarAuth } from "../../../../../lib/auth/manejador";
import { esProveedor, proveedoresActivos } from "../../../../../lib/auth/proveedores";

export const dynamic = "force-dynamic";

const RUTA_CONTINUAR = "/entrar/continuar";

export async function GET(peticion: Request, { params }: { params: Promise<{ proveedor: string }> }): Promise<Response> {
  const { proveedor } = await params;
  const { config } = obtenerAuth();
  const volver = (error: string) => Response.redirect(`${config.urlWeb}/entrar?error=${error}`, 302);
  if (!esProveedor(proveedor) || !proveedoresActivos(config).includes(proveedor)) return volver("proveedor");
  const cabeceras = new Headers(peticion.headers);
  cabeceras.delete("cookie");
  const respuesta = await llamarAuth("/sign-in/social", {
    cuerpo: { provider: proveedor, callbackURL: RUTA_CONTINUAR, errorCallbackURL: "/entrar", disableRedirect: true },
    cabeceras,
  });
  if (!respuesta.ok) return volver("proveedor");
  const { url } = (await respuesta.json().catch(() => ({}))) as { url?: string };
  let destino: URL;
  try {
    destino = new URL(url ?? "");
  } catch {
    return volver("proveedor");
  }
  // Solo el proveedor (https) o, en local con el simulado, la propia web.
  const permitidos = new Set(["https://accounts.google.com", "https://login.microsoftonline.com"]);
  if (config.oauthSimulado) permitidos.add(new URL(config.urlWeb).origin);
  if (!permitidos.has(destino.origin)) return volver("proveedor");
  const salida = new Headers({ Location: destino.toString(), "Cache-Control": "no-store" });
  for (const galleta of respuesta.headers.getSetCookie()) salida.append("Set-Cookie", galleta);
  return new Response(null, { status: 302, headers: salida });
}
