import "../../../componentes/acceso/acceso.css";

import { Mail } from "lucide-react";
import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { MarcoAlta } from "../../../componentes/alta/MarcoAlta";
import { PanelBeneficios } from "../../../componentes/alta/PanelBeneficios";
import { AyudaWhatsApp } from "../../../componentes/AyudaWhatsApp";
import { ultimoEnlaceDelBuzon } from "../../../lib/auth/buzon_local";
import { CLAVES_AUTH } from "../../../lib/auth/claves_auth.generado";
import { enlaceLocal } from "../../../lib/auth/enlace_local";
import { llamarAuth } from "../../../lib/auth/manejador";
import {
  COOKIE_CORREO_PENDIENTE,
  COOKIE_REENVIO_VERIFICACION,
  OPCIONES_GALLETA,
  RUTA_TRAS_VERIFICAR,
  segundosParaReenviar,
} from "../../../lib/auth/registro";
import { dejarAviso } from "../../../lib/aviso_pagina";
import { planDeInteres } from "../../../lib/plan_interes";
import { COOKIE_PLAN_INTERES, planElegido } from "../../../lib/planes";

export const metadata: Metadata = { title: "Revisa tu correo" };

/** Los buzones más usados, en otra pestaña para no perder esta pantalla. */
const BUZONES = [
  { nombre: "Gmail", href: "https://mail.google.com/" },
  { nombre: "Outlook", href: "https://outlook.live.com/mail/" },
] as const;

/**
 * «Reenviar el correo» al correo pendiente (nunca a uno escrito en la pantalla). Uno por minuto desde este navegador; además, la web
 * no manda más de unos pocos por hora a un mismo correo (`servidor.ts`) y la respuesta es la misma si no mandó nada.
 */
async function corregirCorreo(datos: FormData) {
  "use server";
  // Cuarta vuelta (T50): el borrador vuelve a /registro con el aviso de esta acción, no con `?corregir=1` en la dirección.
  await dejarAviso("/registro", { corregir: "1" });
  const plan = planElegido(String(datos.get("plan") ?? ""));
  redirect(`/registro${plan ? `?plan=${plan}` : ""}`);
}

async function reenviar() {
  "use server";
  const galletas = await cookies();
  const correo = galletas.get(COOKIE_CORREO_PENDIENTE)?.value;
  if (!correo) redirect("/verificar-correo");
  if (segundosParaReenviar(galletas.get(COOKIE_REENVIO_VERIFICACION)?.value) > 0) redirect("/verificar-correo?reenvio=espera");
  galletas.set(COOKIE_REENVIO_VERIFICACION, String(Date.now()), OPCIONES_GALLETA);
  const cabeceras = new Headers(await headers());
  cabeceras.delete("cookie");
  const respuesta = await llamarAuth("/send-verification-email", { cuerpo: { email: correo, callbackURL: RUTA_TRAS_VERIFICAR }, cabeceras });
  redirect(`/verificar-correo?reenvio=${respuesta.ok ? "listo" : "error"}`);
}

const REENVIOS: Record<string, { clase: string; rol: "status" | "alert"; texto: string }> = {
  listo: { clase: "exito", rol: "status", texto: "Te mandamos otro correo. Puede tardar unos minutos en llegar." },
  espera: { clase: "info", rol: "status", texto: "El correo salió hace muy poco. Espera un minuto antes de pedir otro." },
  error: { clase: "error", rol: "alert", texto: "No pudimos reenviar el correo. Espera un momento y prueba de nuevo." },
};

export default async function RevisaCorreo({ searchParams }: { searchParams: Promise<{ reenvio?: string }> }) {
  const { reenvio } = await searchParams;
  const galletas = await cookies();
  const correo = galletas.get(COOKIE_CORREO_PENDIENTE)?.value;
  // Solo local: primero la memoria; si el proceso se reinició, el último correo de verificación del buzón.
  const enlace = correo ? (enlaceLocal(correo) ?? (await ultimoEnlaceDelBuzon(correo))) : null;
  const plan = correo ? planDeInteres(galletas.get(COOKIE_PLAN_INTERES)?.value, correo) : null;
  const aviso = reenvio && Object.hasOwn(REENVIOS, reenvio) ? REENVIOS[reenvio] : null;
  return (
    <MarcoAlta paso={1} panel={<PanelBeneficios saludo="Apenas confirmes tu correo, te pido el nombre de tu negocio y vemos qué comprar." />}>
      <div className="cuenta verificar">
        <h1>Revisa tu correo</h1>
        <div className="verificar__sobre">
          <Mail size={24} strokeWidth={1.75} aria-hidden="true" />
          {correo ? (
            <p className="sin-margen">
              Te enviamos un enlace a <strong className="verificar__correo">{correo}</strong>
            </p>
          ) : (
            <p className="sin-margen">Te enviamos un enlace para confirmar tu cuenta.</p>
          )}
        </div>
        <p className="verificar__que-sigue">
          Ábrelo y sigues directo a registrar tu empresa. El enlace dura {CLAVES_AUTH.verificacion_correo_vigencia_horas} horas.
        </p>
        {aviso && (
          <div className={`aviso ${aviso.clase}`} role={aviso.rol}>
            <p>{aviso.texto}</p>
          </div>
        )}
        <div className="verificar__buzones">
          {BUZONES.map((b) => (
            <a key={b.nombre} className="btn sec2" href={b.href} target="_blank" rel="noopener noreferrer">
              Abrir {b.nombre}
              <span className="oculto-visual"> (se abre en otra pestaña)</span>
            </a>
          ))}
        </div>
        <div className="verificar__ayuda">
          <p className="sin-margen">
            <strong>¿No llega?</strong> Revisa la carpeta de spam o de promociones.
          </p>
          {correo && (
            <div className="verificar__acciones">
              <form action={reenviar}>
                <button className="link-boton" type="submit">
                  Reenviar el correo
                </button>
              </form>
              <form action={corregirCorreo}>
                <input type="hidden" name="plan" value={plan ?? ""} />
                <button className="link-boton" type="submit">
                  Corregir mi correo
                </button>
              </form>
            </div>
          )}
          <AyudaWhatsApp mensaje="Hola, creé mi cuenta en Abasto y no me llega el correo para confirmarla." />
        </div>
        {enlace && (
          <div className="aviso info">
            <p>
              <strong>Solo ambiente local:</strong> <a className="link-local" href={enlace}>Confirmar mi correo</a>
            </p>
          </div>
        )}
        {!enlace && process.env.ABASTO_AMBIENTE === "local" && (
          <div className="aviso info">
            <p>
              <strong>Solo ambiente local:</strong> no hay correo de verificación para esta dirección. Si ya tenías cuenta con ella,
              el registro no envía nada: entra con tu contraseña o recupérala. Los correos del buzón están en{" "}
              <a className="link-local" href="/dev/correos">/dev/correos</a>.
            </p>
          </div>
        )}
        <p className="sec sin-margen">
          ¿Ya lo confirmaste en otro equipo? <Link href="/entrar">Entrar</Link>
        </p>
      </div>
    </MarcoAlta>
  );
}
