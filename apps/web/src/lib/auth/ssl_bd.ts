import type { PoolConfig } from "pg";

// TLS de la conexión de la web a Supabase (proto/despliegue). Supabase firma sus certificados con una autoridad propia que no viene
// en Node; en Vercel no hay archivos donde dejarla, así que llega como texto PEM en `BD_WEB_CA` (pegado desde el certificado que
// se descarga en Supabase > Database > SSL Configuration). Con `BD_WEB_CA` la conexión exige ese certificado y el nombre del
// servidor (equivale a `sslmode=verify-full`); sin ella, la URL queda tal cual (local y CI).

const PARAMETROS_TLS = ["sslmode", "sslrootcert", "sslcert", "sslkey", "uselibpqcompat"];

export function conexionConCa(url: string, ca: string | undefined): Pick<PoolConfig, "connectionString" | "ssl"> {
  const pem = ca?.trim().replace(/\\n/g, "\n");
  if (!pem) return { connectionString: url };
  if (!pem.includes("-----BEGIN CERTIFICATE-----")) throw new Error("BD_WEB_CA debe ser un certificado PEM");
  const destino = new URL(url);
  // node-postgres deja que lo que dice la URL mande sobre `ssl`: se quitan sus parámetros de TLS para que mande este.
  for (const parametro of PARAMETROS_TLS) destino.searchParams.delete(parametro);
  return { connectionString: destino.toString(), ssl: { ca: pem, rejectUnauthorized: true } };
}
