// Cabeceras de seguridad de la web (06 RF-SEG-018.CA1 y CA7).

const UN_ANIO_EN_SEGUNDOS = 31_536_000;

// Un nonce de CSP es base64 (o base64url); un origen, esquema y servidor sin comillas, espacios ni separadores.
const FORMA_NONCE = /^[A-Za-z0-9+/_-]+={0,2}$/;
const FORMA_ORIGEN = /^https?:\/\/[^\s;,'"]+$/;

/**
 * Cabeceras de seguridad de cada respuesta de la web. La política no permite guiones de terceros: `script-src`
 * solo admite los de la propia web con el nonce de la petición, y `connect-src` solo la propia web y los
 * orígenes que se le pasen (el monitoreo y, más adelante, el almacenamiento de archivos).
 */
export function cabecerasSeguridad(opciones: { nonce: string; origenesConexion: string[] }): Record<string, string> {
  const { nonce, origenesConexion } = opciones;
  if (!FORMA_NONCE.test(nonce)) throw new Error("El nonce de la política de seguridad no tiene la forma esperada");
  for (const origen of origenesConexion) {
    if (!FORMA_ORIGEN.test(origen)) throw new Error("Un origen de conexión no tiene la forma esperada");
  }
  const politica = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}'`,
    `connect-src ${["'self'", ...origenesConexion].join(" ")}`,
    "img-src 'self' data: blob:",
    "object-src 'none'",
    "base-uri 'self'",
    "frame-ancestors 'none'",
    "form-action 'self'",
  ].join("; ");
  return {
    "Content-Security-Policy": politica,
    "Strict-Transport-Security": `max-age=${UN_ANIO_EN_SEGUNDOS}; includeSubDomains`,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  };
}

/**
 * Las cabeceras de seguridad que no dependen de la petición (todas menos la política de contenido, que lleva el
 * nonce y solo el proxy puede ponerla). Las usa `next.config.ts` para lo que el proxy no cubre: `_next/static`,
 * `_next/image` y `favicon.ico`.
 */
export function cabecerasEstaticas(): Record<string, string> {
  const todas = cabecerasSeguridad({ nonce: "estatica", origenesConexion: [] });
  return Object.fromEntries(Object.entries(todas).filter(([nombre]) => nombre !== "Content-Security-Policy"));
}
