import "../../../../componentes/acceso/acceso.css";

import { randomUUID } from "node:crypto";

import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../../lib/api";
import { copiarCookies, llamarAuth } from "../../../../lib/auth/manejador";
import { sesionActual } from "../../../../lib/auth/sesion";
import { dejarAviso, tomarAviso } from "../../../../lib/aviso_pagina";
import { RUTA_ACEPTAR_TERMINOS } from "../../../../lib/entrada";
import { COOKIE_INVITACION, esParaLaPersona, esperarInvitacion } from "../../../../lib/invitacion";
import { salir } from "../../../(app)/acciones";
import { seguirSinUnirme } from "../acciones";

export const metadata: Metadata = { title: "Tu invitación" };

/** Segundos de la función en Vercel: deja esperar a que la API despierte (`PLAZO_PAGINA_MS`). */
export const maxDuration = 60;

const ROLES: Record<string, string> = { administrador: "Administrador", comprador: "Comprador", encargado_sucursal: "Encargado de sucursal" };
const QUE_HACE: Record<string, string> = {
  administrador: "Vas a poder configurar la empresa, invitar a tu equipo y aprobar órdenes de compra.",
  comprador: "Vas a poder revisar las sugerencias, armar órdenes de compra y pedir su aprobación.",
  encargado_sucursal: "Vas a poder ver las sugerencias de tus sucursales y registrar lo que llega de los proveedores.",
};

async function recordar(token: string, destino: string) {
  "use server";
  (await cookies()).set(COOKIE_INVITACION, token, { httpOnly: true, sameSite: "lax", maxAge: 7 * 24 * 3600, path: "/" });
  redirect(destino);
}

async function unirme(token: string) {
  "use server";
  const r = await llamarApi<{ empresa_id: string }>("/api/v1/invitaciones/aceptar", { metodo: "POST", cuerpo: { token }, idempotencia: randomUUID() });
  // El mensaje de este error trae el correo invitado: la página ya dice, sin él, que no es para esta cuenta.
  if (!r.ok && r.error.codigo === "CORREO_NO_COINCIDE") redirect(`/invitacion/${token}`);
  if (!r.ok && r.error.codigo === "TERMINOS_PENDIENTES") await recordar(token, RUTA_ACEPTAR_TERMINOS); // vuelve aquí después de aceptar
  if (!r.ok) {
    // Tercera vuelta (#6): el mensaje va en la cookie del aviso, no en la dirección.
    await dejarAviso(`/invitacion/${token}`, { error: r.error.mensaje });
    redirect(`/invitacion/${token}`);
  }
  const galletas = await cookies();
  galletas.delete(COOKIE_INVITACION);
  const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: r.datos.empresa_id }, cabeceras: new Headers(await headers()) });
  if (activa.ok) copiarCookies(activa, galletas);
  redirect("/inicio?bienvenida=1");
}

function Seguir({ texto }: { texto: string }) {
  return (
    <form action={seguirSinUnirme}>
      <button className="link-boton" type="submit">
        {texto}
      </button>
    </form>
  );
}

export default async function Invitacion({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const { error } = await tomarAviso(`/invitacion/${token}`);
  const [consulta, sesion] = await Promise.all([esperarInvitacion(token), sesionActual()]);
  const salida = sesion ? <Seguir texto="Seguir con mi cuenta" /> : <Link href="/entrar">Ir a entrar</Link>;
  if (consulta.estado === "sin_respuesta") {
    return (
      <div className="cuenta">
        <h1>No pudimos revisar tu invitación</h1>
        <p>Abasto tardó más de lo normal en responder. Tu invitación sigue ahí: espera un momento y prueba de nuevo.</p>
        <div className="form-col">
          <a className="btn" href={`/invitacion/${encodeURIComponent(token)}`}>
            Reintentar
          </a>
          {salida}
        </div>
      </div>
    );
  }
  if (consulta.estado === "no_sirve") {
    return (
      <div className="cuenta">
        <h1>La invitación no sirve</h1>
        <p>{consulta.mensaje}</p>
        {salida}
      </div>
    );
  }
  const i = consulta.datos;
  // Con otra cuenta no se muestra nada de la invitación: ni la empresa, ni quién invitó, ni el correo invitado.
  if (sesion && !esParaLaPersona(i, sesion)) {
    return (
      <div className="cuenta">
        <h1>Esta invitación no es para esta cuenta</h1>
        <p>Entraste como {sesion.correo}. Si la invitación es tuya, sal, abre de nuevo su enlace y entra con el correo al que te llegó.</p>
        <div className="form-col">
          {salida}
          <form action={salir}>
            <button className="link-boton" type="submit">
              Salir o entrar con otra cuenta
            </button>
          </form>
        </div>
      </div>
    );
  }
  return (
    <div className="cuenta">
      <h1>Te invitaron a {i.empresa_nombre}</h1>
      <p>
        {i.invitada_por_nombre ?? "Un Administrador"} te invitó a unirte como <strong>{ROLES[i.rol] ?? i.rol}</strong>. {QUE_HACE[i.rol]}
      </p>
      <p className="sec">La invitación es para {i.correo} y vence el {new Date(i.vence_en).toLocaleDateString("es-CL", { timeZone: "America/Santiago" })}.</p>
      {error && (
        <div className="error-campo" role="alert">
          {error}
        </div>
      )}
      {sesion && (
        <div className="form-col">
          <form action={unirme.bind(null, token)}>
            <button className="btn" type="submit">
              Unirme a {i.empresa_nombre}
            </button>
          </form>
          <Seguir texto="Ahora no, seguir sin unirme" />
        </div>
      )}
      {!sesion && (
        <div className="form-col">
          <form action={recordar.bind(null, token, `/registro?correo=${encodeURIComponent(i.correo)}`)}>
            <button className="btn" type="submit">
              Crear mi cuenta
            </button>
          </form>
          <form action={recordar.bind(null, token, "/entrar")}>
            <button className="btn sec2" type="submit">
              Ya tengo cuenta: entrar
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
