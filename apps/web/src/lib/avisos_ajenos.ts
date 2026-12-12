// Revisión #36: muchas páginas muestran como aviso lo que trae `?ok=`, `?error=` o `?mensaje=`. Abasto los pone al redirigir
// después de una acción (petición del mismo sitio). Un enlace que llega de afuera (correo, chat, otro sitio) podría traer un
// texto falso («Tu cuenta fue bloqueada, llama al…») que aparecería con el diseño de Abasto. Si la petición no viene del propio
// sitio, se quitan esos parámetros, salvo un código corto y cerrado (`token_vencido`) que la página traduce a su propio texto.

export const PARAMETROS_DE_AVISO = ["ok", "error", "mensaje"] as const;
const CODIGO = /^[A-Za-z0-9_]{1,40}$/;

/** `Sec-Fetch-Site` lo pone el navegador y una página no lo puede falsificar. Sin la cabecera (navegador antiguo) no se confía. */
export function vieneDelMismoSitio(cabeceras: Headers): boolean {
  return cabeceras.get("sec-fetch-site") === "same-origin";
}

/** La dirección sin los avisos de texto libre, o `null` si no hay nada que quitar. */
export function sinAvisosAjenos(url: URL, cabeceras: Headers): URL | null {
  if (vieneDelMismoSitio(cabeceras)) return null;
  const limpia = new URL(url);
  let cambio = false;
  for (const nombre of PARAMETROS_DE_AVISO) {
    const valores = limpia.searchParams.getAll(nombre);
    if (valores.length === 0) continue;
    if (valores.length === 1 && CODIGO.test(valores[0] ?? "")) continue;
    limpia.searchParams.delete(nombre);
    cambio = true;
  }
  return cambio ? limpia : null;
}
