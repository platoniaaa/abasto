import "../../../componentes/acceso/acceso.css";

import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { BotonesProveedor } from "../../../componentes/acceso/BotonesProveedor";
import { MarcoAlta } from "../../../componentes/alta/MarcoAlta";
import { PanelBeneficios } from "../../../componentes/alta/PanelBeneficios";
import { Etiqueta } from "../../../componentes/Etiqueta";
import { CLAVES_AUTH } from "../../../lib/auth/claves_auth.generado";
import { copiarCookies, llamarAuth } from "../../../lib/auth/manejador";
import { proveedoresActivos } from "../../../lib/auth/proveedores";
import {
  COOKIE_BORRADOR_REGISTRO,
  COOKIE_CORREO_PENDIENTE,
  COOKIE_REENVIO_VERIFICACION,
  leerBorrador,
  OPCIONES_GALLETA,
  RUTA_TRAS_VERIFICAR,
  valorBorrador,
} from "../../../lib/auth/registro";
import { obtenerAuth } from "../../../lib/auth/servidor";
import { dejarAviso, tomarAviso } from "../../../lib/aviso_pagina";
import { valorPlanInteres } from "../../../lib/plan_interes";
import { COOKIE_PLAN_INTERES, NOMBRE_PLAN, planElegido } from "../../../lib/planes";

export const metadata: Metadata = { title: "Crea tu cuenta" };

async function crear(datos: FormData) {
  "use server";
  const nombre = String(datos.get("nombre") ?? "");
  const correo = String(datos.get("correo") ?? "").trim().toLowerCase();
  const plan = planElegido(String(datos.get("plan") ?? ""));
  const invitado = datos.get("invitado") === "1";
  const galletas = await cookies();
  // Lo escrito vuelve al formulario si algo falla, y a «Corregir mi correo»: el nombre y el correo, nunca la contraseña.
  galletas.set(COOKIE_BORRADOR_REGISTRO, valorBorrador({ nombre, correo }), OPCIONES_GALLETA);
  const cabeceras = new Headers(await headers());
  cabeceras.delete("cookie");
  const respuesta = await llamarAuth("/sign-up/email", {
    cuerpo: { name: nombre, email: correo, password: String(datos.get("clave") ?? ""), acepta_terminos: datos.get("terminos") === "si", callbackURL: RUTA_TRAS_VERIFICAR },
    cabeceras,
  });
  if (!respuesta.ok) {
    const cuerpo = (await respuesta.json().catch(() => null)) as { error?: { mensaje?: string; campos?: { mensaje: string }[] } } | null;
    const mensaje = cuerpo?.error?.campos?.[0]?.mensaje ?? cuerpo?.error?.mensaje ?? "No pudimos crear tu cuenta. Revisa los datos y prueba de nuevo.";
    // Tercera vuelta (#6): el mensaje va en la cookie del aviso, no en la dirección. Un enlace ajeno con `?error=` no muestra nada.
    await dejarAviso("/registro", { error: mensaje });
    const busqueda = new URLSearchParams({ ...(plan ? { plan } : {}), ...(invitado ? { invitado: "1" } : {}) }).toString();
    redirect(`/registro${busqueda ? `?${busqueda}` : ""}`);
  }
  copiarCookies(respuesta, galletas); // prueba, al confirmar el correo, que la contraseña se eligió en este navegador
  // Quien llegó desde "Hablemos" del plan Pago: crear-empresa se lo recuerda.
  // TODO(definitiva): registrar la solicitud de paso a Pago (entidad solicitud_plan_pago, 01) en vez de solo recordarla en el navegador.
  if (plan) galletas.set(COOKIE_PLAN_INTERES, valorPlanInteres(plan, correo), { httpOnly: true, sameSite: "lax", maxAge: 7 * 24 * 3600, path: "/" });
  else galletas.delete(COOKIE_PLAN_INTERES); // el que hubiera lo eligió otra persona, o esta cambió de idea
  galletas.set(COOKIE_CORREO_PENDIENTE, correo, OPCIONES_GALLETA);
  // El correo acaba de salir: «Reenviar el correo» espera su minuto antes de mandar otro.
  galletas.set(COOKIE_REENVIO_VERIFICACION, String(Date.now()), OPCIONES_GALLETA);
  redirect("/verificar-correo");
}

type Busqueda = { plan?: string; correo?: string; invitado?: string };

export default async function CrearCuenta({ searchParams }: { searchParams: Promise<Busqueda> }) {
  const { plan: planUrl, correo: correoInvitacion, invitado } = await searchParams;
  const { error, corregir } = await tomarAviso("/registro");
  const plan = planElegido(planUrl);
  const deInvitacion = Boolean(correoInvitacion) || invitado === "1";
  // Lo escrito antes vuelve solo cuando hace falta: tras un error o al corregir el correo, los dos con el aviso de una acción (no
  // con la dirección: `?corregir=1` mostraba por una hora los datos de quien se registró antes, cuarta vuelta T50). Así, en un
  // computador compartido, quien abre /registro después no ve los datos de otra persona.
  const borrador = error || corregir ? leerBorrador((await cookies()).get(COOKIE_BORRADOR_REGISTRO)?.value) : null;
  const correo = correoInvitacion ?? borrador?.correo ?? "";
  const activos = proveedoresActivos(obtenerAuth().config);
  const gratis = deInvitacion ? null : (
    <p className="registro__gratis sin-margen">
      <Etiqueta>Gratis para siempre, sin tarjeta</Etiqueta>
    </p>
  );
  // Por defecto Abasto se presenta; a quien viene invitado le dice para qué es su cuenta.
  const saludo = deInvitacion ? "Con tu cuenta entras a la empresa que te invitó y ves lo que hay que comprar." : undefined;
  return (
    <MarcoAlta paso={1} panel={<PanelBeneficios saludo={saludo} />}>
      <div className="cuenta registro">
        <header className="cuenta__cabeza">
          <h1>Crea tu cuenta</h1>
          <p className="sec sin-margen">
            {deInvitacion ? "Con tu cuenta te unes a la empresa que te invitó." : "Después registras tu empresa y Abasto te muestra qué comprar esta semana."}
          </p>
        </header>
        {plan && (
          <div className="aviso info" role="status">
            <p>
              Elegiste el plan {NOMBRE_PLAN[plan]}. Tu cuenta parte gratis, sin fecha de término, y conversamos el cambio cuando quieras, sin que
              pierdas nada de lo que cargues.
            </p>
          </div>
        )}
        {corregir && !error && (
          <div className="aviso info" role="status">
            <p>Corrige tu correo y crea la cuenta de nuevo: te mandamos otro enlace.</p>
          </div>
        )}
        {error && (
          <div className="aviso error" role="alert">
            <p>{error}</p>
          </div>
        )}
        <BotonesProveedor registro activos={activos}>
          {gratis}
        </BotonesProveedor>
        <form className="form-col registro__formulario" action={crear}>
          {plan && <input type="hidden" name="plan" value={plan} />}
          {deInvitacion && <input type="hidden" name="invitado" value="1" />}
          <div className="campo">
            <label htmlFor="nombre">Tu nombre</label>
            <input id="nombre" name="nombre" type="text" autoComplete="name" required maxLength={80} defaultValue={borrador?.nombre ?? ""} />
          </div>
          <div className="campo">
            <label htmlFor="correo">Correo</label>
            <input id="correo" name="correo" type="email" autoComplete="email" required defaultValue={correo} autoFocus={Boolean(corregir)} />
          </div>
          <div className="campo">
            <label htmlFor="clave">Contraseña</label>
            <input
              id="clave"
              name="clave"
              type="password"
              autoComplete="new-password"
              required
              minLength={CLAVES_AUTH.contrasena_largo_min}
              aria-describedby="clave-ayuda"
            />
            <p className="campo__ayuda" id="clave-ayuda">
              Al menos {CLAVES_AUTH.contrasena_largo_min} caracteres. No puede ser tu correo.
            </p>
          </div>
          <label className="check">
            <input type="checkbox" name="terminos" value="si" required />
            <span>
              Acepto los <Link href="/terminos" target="_blank">términos de servicio</Link> y la <Link href="/privacidad" target="_blank">política de privacidad</Link>
            </span>
          </label>
          <div className="registro__enviar">
            <button className="btn" type="submit">
              Crear cuenta
            </button>
            {activos.length === 0 && gratis}
          </div>
          <p className="sin-margen">
            ¿Ya tienes cuenta? <Link href="/entrar">Entrar</Link>
          </p>
        </form>
      </div>
    </MarcoAlta>
  );
}
