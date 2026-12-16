import "../../../componentes/acceso/acceso.css";

import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { BotonesProveedor } from "../../../componentes/acceso/BotonesProveedor";
import { LimpiezaSesion } from "../../../componentes/app/LimpiezaSesion";
import { copiarCookies, llamarAuth } from "../../../lib/auth/manejador";
import { nombresProveedores, proveedoresActivos } from "../../../lib/auth/proveedores";
import { COOKIE_CORREO_PENDIENTE, COOKIE_REENVIO_VERIFICACION, OPCIONES_GALLETA, RUTA_TRAS_VERIFICAR } from "../../../lib/auth/registro";
import { obtenerAuth } from "../../../lib/auth/servidor";
import { cookieDe, destinoTrasEntrar } from "../../../lib/entrada";

export const metadata: Metadata = { title: "Entrar" };

/** Segundos de la función en Vercel: cubre `PLAZO_TOTAL_MS`. */
export const maxDuration = 60;

async function entrar(datos: FormData) {
  "use server";
  const correo = String(datos.get("correo") ?? "").trim().toLowerCase();
  const clave = String(datos.get("clave") ?? "");
  if (!correo || !clave) redirect("/entrar?error=faltan");
  const cabeceras = new Headers(await headers());
  cabeceras.delete("cookie");
  const ingreso = await llamarAuth("/sign-in/email", { cuerpo: { email: correo, password: clave }, cabeceras });
  const galletas = await cookies();
  if (!ingreso.ok) {
    const cuerpo = (await ingreso.json().catch(() => null)) as { error?: { codigo?: string } } | null;
    const codigo = cuerpo?.error?.codigo;
    if (codigo === "CORREO_NO_VERIFICADO") {
      await llamarAuth("/send-verification-email", { cuerpo: { email: correo, callbackURL: RUTA_TRAS_VERIFICAR }, cabeceras });
      galletas.set(COOKIE_CORREO_PENDIENTE, correo, OPCIONES_GALLETA);
      galletas.set(COOKIE_REENVIO_VERIFICACION, String(Date.now()), OPCIONES_GALLETA);
      redirect("/verificar-correo");
    }
    redirect(`/entrar?error=${codigo === "DEMASIADAS_SOLICITUDES" ? "muchos" : "datos"}`);
  }
  copiarCookies(ingreso, galletas);
  // B10: con la segunda clave activa, Better Auth no abre la sesión todavía: deja su cookie firmada y pide el código.
  const resultado = (await ingreso.clone().json().catch(() => null)) as { twoFactorRedirect?: boolean } | null;
  if (resultado?.twoFactorRedirect) redirect("/entrar/segunda-clave");
  // Quien abrió su invitación antes de entrar vuelve a ella para unirse a la empresa (lo decide `destinoTrasEntrar`).
  redirect(await destinoTrasEntrar(cookieDe(ingreso), cabeceras, galletas));
}

/** Los mensajes de error, con los proveedores que están activos (uno que no lo está no se nombra). */
function errores(proveedores: string): Record<string, string> {
  return {
    faltan: "Escribe tu correo y tu contraseña.",
    datos: "El correo o la contraseña no son correctos.",
    muchos: "Hiciste muchos intentos. Espera un momento y vuelve a probar.",
    sesion: "No pudimos abrir tu sesión. Vuelve a entrar.",
    INVALID_TOKEN: "El enlace venció o ya se usó. Pide uno nuevo.",
    TOKEN_EXPIRED: "El enlace venció. Entra con tu correo y tu contraseña y te mandamos uno nuevo.",
    proveedor: "No pudimos abrir el ingreso con ese proveedor. Prueba de nuevo o entra con tu correo.",
    CORREO_PROVEEDOR_NO_VERIFICADO: `Tu cuenta de ${proveedores || "ese proveedor"} no tiene el correo verificado. Verifícalo allá o entra con tu correo.`,
    account_not_linked: "Ya existe una cuenta con ese correo y no la pudimos unir. Entra con tu contraseña.",
    state_mismatch: "El ingreso tardó demasiado o se abrió en otra pestaña. Vuelve a intentarlo.",
    state_not_found: "El ingreso tardó demasiado o se abrió en otra pestaña. Vuelve a intentarlo.",
    access_denied: "Cancelaste el ingreso con el proveedor.",
  };
}

export default async function Entrar({ searchParams }: { searchParams: Promise<{ error?: string; verificado?: string; restablecida?: string; cuenta?: string }> }) {
  const { error, verificado, restablecida, cuenta } = await searchParams;
  const activos = proveedoresActivos(obtenerAuth().config);
  const mensajes = errores(nombresProveedores(activos));
  return (
    <>
      <LimpiezaSesion />
      <div className="cuenta">
        <div className="cuenta__cabeza">
          <h1>Entrar a Abasto</h1>
          <p className="sec sin-margen">Te decimos qué comprar, cuánto y cuándo.</p>
        </div>
        {verificado && !error && (
          <div className="aviso exito" role="status">
            <p>Tu correo quedó confirmado. Ya puedes entrar.</p>
            <p>
              Si lo confirmaste en otro equipo, te enviamos un correo para crear tu contraseña. También puedes{" "}
              <Link href="/recuperar">pedirlo aquí</Link>.
            </p>
          </div>
        )}
        {restablecida && (
          <div className="aviso exito" role="status">
            <p>Guardamos tu contraseña nueva. Entra con ella.</p>
          </div>
        )}
        {cuenta === "eliminada" && (
          <div className="aviso exito" role="status">
            <p>Eliminamos tu cuenta y te enviamos un correo para confirmarlo.</p>
          </div>
        )}
        <BotonesProveedor activos={activos} />
        <form className="form-col" action={entrar}>
          <div className="campo">
            <label htmlFor="correo">Correo</label>
            <input id="correo" name="correo" type="email" autoComplete="email" required />
          </div>
          <div className="campo">
            <label htmlFor="clave">Contraseña</label>
            <input id="clave" name="clave" type="password" autoComplete="current-password" required />
          </div>
          {error && (
            <div className="error-campo" role="alert">
              {Object.hasOwn(mensajes, error) ? mensajes[error] : mensajes.sesion}
            </div>
          )}
          <button className="btn" type="submit">
            Entrar
          </button>
          <div className="cuenta__enlaces">
            <p className="sin-margen">
              <Link href="/recuperar">¿Olvidaste tu contraseña?</Link>
            </p>
            <p className="sin-margen">
              ¿Primera vez? <Link href="/registro">Crear cuenta gratis</Link>
            </p>
          </div>
        </form>
      </div>
    </>
  );
}
