import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { copiarCookies, llamarAuth } from "../../../../lib/auth/manejador";
import { limpiarCodigo } from "../../../../lib/auth/segunda_clave";
import { cookieDe, destinoTrasEntrar } from "../../../../lib/entrada";

export const metadata: Metadata = { title: "Código de tu segunda clave" };

/** Segundos de la función en Vercel: cubre `PLAZO_TOTAL_MS`. */
export const maxDuration = 60;

const ESTADO_DEMASIADAS = 429;

/** Segundo paso del ingreso (B10): el código de la app o uno de respaldo. Better Auth guarda el paso pendiente en su cookie firmada. */
async function verificar(datos: FormData) {
  "use server";
  const codigo = limpiarCodigo(String(datos.get("codigo") ?? ""));
  if (codigo === null) redirect("/entrar/segunda-clave?error=forma");
  const cabeceras = new Headers(await headers());
  const ruta = codigo.tipo === "totp" ? "/two-factor/verify-totp" : "/two-factor/verify-backup-code";
  const r = await llamarAuth(ruta, { cuerpo: { code: codigo.codigo }, cabeceras });
  if (!r.ok) redirect(`/entrar/segunda-clave?error=${r.status === ESTADO_DEMASIADAS ? "muchos" : "codigo"}`);
  const galletas = await cookies();
  copiarCookies(r, galletas);
  // Revisión #12: quien entró con Google ya tiene sesión; Better Auth la marca y no manda cookie nueva, así que sigue con la suya.
  const cookie = cookieDe(r) || (cabeceras.get("cookie") ?? "");
  cabeceras.delete("cookie");
  redirect(await destinoTrasEntrar(cookie, cabeceras, galletas));
}

const ERRORES: Record<string, string> = {
  forma: "Escribe los 6 dígitos de tu app o uno de tus códigos de respaldo.",
  codigo: "El código no es correcto o ya cambió. Si pasó mucho rato, vuelve a entrar con tu contraseña.",
  muchos: "Hiciste muchos intentos. Espera un momento y vuelve a probar.",
};

export default async function CodigoAlEntrar({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  return (
    <>
      <h1>Escribe tu código</h1>
      <p className="sec">Abre tu app de códigos y escribe los 6 dígitos de Abasto. Si no tienes el celular, usa un código de respaldo.</p>
      <form className="form-col" action={verificar}>
        <div className="campo">
          <label htmlFor="codigo">Código</label>
          <input id="codigo" name="codigo" autoComplete="one-time-code" required />
        </div>
        {error && (
          <div className="error-campo" role="alert">
            {ERRORES[error] ?? ERRORES.codigo}
          </div>
        )}
        <button className="btn" type="submit">
          Entrar
        </button>
        <p className="sin-margen sec">Si perdiste el celular y tus códigos de respaldo, escríbenos para recuperar tu cuenta.</p>
      </form>
    </>
  );
}
