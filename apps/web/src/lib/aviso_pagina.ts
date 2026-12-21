// El aviso que una acción deja para la página a la que redirige («Guardé los cambios», «Alguien cambió este producto...»).
// Va en una cookie de la propia persona y dura segundos, no en la dirección: un texto puesto en `?ok=` o `?error=` de un enlace
// ajeno nunca aparece como aviso de Abasto (una cookie no se puede poner desde otro sitio). Cada aviso vale solo para la ruta
// para la que se dejó. Se ve una vez: la respuesta de la página que lo muestra lo borra (`proxy.ts`, cuarta vuelta T45).
import { cookies } from "next/headers";

import { NOMBRE_AVISO } from "./avisos_ajenos";

const NOMBRE = NOMBRE_AVISO;
const SEGUNDOS = 30;
const LARGO_MAXIMO = 400;

/** `corregir`: la persona pidió corregir su correo en /registro (solo así vuelve su borrador, cuarta vuelta T50). */
export type AvisoDePagina = { ok?: string; error?: string; plan?: string; corregir?: "1" };

function acotar(texto: string | undefined): string | undefined {
  return texto ? texto.slice(0, LARGO_MAXIMO) : undefined;
}

/** Lo deja en la cookie para `ruta` (la ruta a la que redirige la acción, sin consulta). Solo desde una acción o una ruta. */
export async function dejarAviso(ruta: string, aviso: AvisoDePagina): Promise<void> {
  const valor = { ruta, ok: acotar(aviso.ok), error: acotar(aviso.error), plan: acotar(aviso.plan), corregir: aviso.corregir };
  (await cookies()).set(NOMBRE, encodeURIComponent(JSON.stringify(valor)), {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: SEGUNDOS,
  });
}

/** Lo que dejó una acción para `ruta`; vacío si no hay o es de otra ruta. Una página no puede borrar la cookie: la borra el proxy. */
export async function tomarAviso(ruta: string): Promise<AvisoDePagina> {
  const crudo = (await cookies()).get(NOMBRE)?.value;
  if (!crudo) return {};
  try {
    const v = JSON.parse(decodeURIComponent(crudo)) as Record<string, unknown>;
    if (v.ruta !== ruta) return {};
    const texto = (x: unknown) => (typeof x === "string" && x ? x.slice(0, LARGO_MAXIMO) : undefined);
    return { ok: texto(v.ok), error: texto(v.error), plan: texto(v.plan), ...(v.corregir === "1" ? { corregir: "1" as const } : {}) };
  } catch {
    return {};
  }
}
