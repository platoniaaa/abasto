// Guarda, en una cookie corta, el enlace del correo al que iba la persona sin sesión (lib/volver_a.ts) y la manda a entrar.
import { cookies } from "next/headers";

import { obtenerAuth } from "../../../../lib/auth/servidor";
import { COOKIE_VOLVER, SEGUNDOS_VOLVER, rutaDeRegreso } from "../../../../lib/volver_a";

export const dynamic = "force-dynamic";

export async function GET(peticion: Request): Promise<Response> {
  const { config } = obtenerAuth();
  const ruta = rutaDeRegreso(new URL(peticion.url).searchParams.get("a"));
  if (ruta) {
    (await cookies()).set(COOKIE_VOLVER, ruta, { httpOnly: true, sameSite: "lax", path: "/", maxAge: SEGUNDOS_VOLVER });
  }
  return new Response(null, { status: 302, headers: { Location: `${config.urlWeb}/entrar`, "Cache-Control": "no-store" } });
}
