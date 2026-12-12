
// Revisión #36: muchas páginas muestran como aviso lo que trae `?ok=`, `?error=` o `?mensaje=`. Abasto los pone al redirigir
// después de una acción (petición del mismo sitio). Un enlace que llega de afuera (correo, chat, otro sitio) podría traer un
// texto falso («Tu cuenta fue bloqueada, llama al…») que aparecería con el diseño de Abasto. Si la petición no viene del propio
// sitio, se quitan esos parámetros, salvo un código corto y cerrado (`token_vencido`) que la página traduce a su propio texto.

/** La cookie del aviso de una acción (`aviso_pagina.ts`). Aquí y no allá: el proxy la borra y no carga `next/headers`. */
export const NOMBRE_AVISO = "abasto_aviso";

export const PARAMETROS_DE_AVISO = ["ok", "error", "mensaje", "canal_error"] as const;
const CODIGO = /^[A-Za-z0-9_]{1,40}$/;

/** Las páginas que traducen un código de `?error=` a su propio texto (revisión 12-12-2026 #6): un enlace de afuera puede traer un
 * código solo a ellas (Better Auth vuelve a /entrar con `?error=`, el correo de baja a /correo…). Las demás muestran el
 * parámetro tal cual, así que desde afuera no reciben ninguno. Desde la tercera vuelta /registro, /restablecer e /invitacion
 * leen su aviso de la cookie (`tomarAviso`) y ya no muestran `?error=`: siguen aquí solo porque dejarlo pasar no hace daño. */
export const RUTAS_QUE_TRADUCEN_CODIGOS = ["/entrar", "/restablecer", "/recuperar", "/recuperar-contrasena", "/verificar-correo", "/registro", "/aceptar-terminos", "/segunda-clave", "/invitacion", "/correo"] as const;

function traduceCodigos(ruta: string): boolean {
  return RUTAS_QUE_TRADUCEN_CODIGOS.some((r) => ruta === r || ruta.startsWith(`${r}/`));
}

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
    if (valores.length === 1 && CODIGO.test(valores[0] ?? "") && nombre !== "canal_error" && traduceCodigos(limpia.pathname)) continue;
    limpia.searchParams.delete(nombre);
    cambio = true;
  }
  return cambio ? limpia : null;
}
