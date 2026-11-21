// IP del visitante que la web le pasa a la API cuando llama en su nombre (enlace del proveedor; B10, 06 RF-SEG-017).
// En Vercel, `x-forwarded-for` lo escribe la propia plataforma con la IP del visitante; `ABASTO_WEB_IP_CABECERA` nombra la cabecera
// de confianza (vacía = ninguna, como en local). La API solo cree `X-Abasto-Ip-Cliente` si viene con `X-Abasto-Clave-Web`, que es
// `ABASTO_IP_CLAVE_WEB`: el mismo secreto en la web y en la API.

type Entorno = Record<string, string | undefined>;

const IPV4 = /^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}$/;
const IPV6 = /^[0-9a-fA-F:]{2,39}$/;

function ipValida(texto: string | undefined): string | null {
  const ip = texto?.trim();
  if (!ip) return null;
  return IPV4.test(ip) || (ip.includes(":") && IPV6.test(ip)) ? ip : null;
}

/** La IP del visitante según la cabecera de confianza de la web (la última entrada: la que agregó la plataforma), o `null`. */
export function ipDelVisitante(cabeceras: Headers, entorno: Entorno = process.env): string | null {
  const nombre = entorno.ABASTO_WEB_IP_CABECERA?.trim().toLowerCase();
  if (!nombre) return null;
  const partes = (cabeceras.get(nombre) ?? "").split(",").map((p) => p.trim()).filter(Boolean);
  return ipValida(partes.at(-1));
}

/** Las cabeceras para la API con la IP del visitante; vacías si falta la clave compartida o la IP. */
export function cabecerasDeIp(cabeceras: Headers, entorno: Entorno = process.env): Record<string, string> {
  const clave = entorno.ABASTO_IP_CLAVE_WEB?.trim();
  const ip = ipDelVisitante(cabeceras, entorno);
  if (!clave || ip === null) return {};
  return { "X-Abasto-Ip-Cliente": ip, "X-Abasto-Clave-Web": clave };
}
