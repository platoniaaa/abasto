import { randomUUID } from "node:crypto";

import { cookies, headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../../lib/api";
import { copiarCookies, llamarAuth } from "../../../../lib/auth/manejador";
import { obtenerAuth } from "../../../../lib/auth/servidor";
import { sesionActual } from "../../../../lib/auth/sesion";
import { COOKIE_INVITACION } from "../../../../lib/invitacion";

type InvitacionPublica = { correo: string; rol: string; empresa_nombre: string; invitada_por_nombre: string | null; vence_en: string };

const ROLES: Record<string, string> = { administrador: "Administrador", comprador: "Comprador", encargado_sucursal: "Encargado de sucursal" };
const QUE_HACE: Record<string, string> = {
  administrador: "Vas a poder configurar la empresa, invitar a tu equipo y aprobar órdenes de compra.",
  comprador: "Vas a poder revisar las sugerencias, armar órdenes de compra y pedir su aprobación.",
  encargado_sucursal: "Vas a poder ver las sugerencias de tus sucursales y registrar lo que llega de los proveedores.",
};

/** `/consultar` es pública: el token va en el cuerpo y es su único control (07 RF-API-008; T12-1). */
async function consultar(token: string): Promise<{ ok: true; datos: InvitacionPublica } | { ok: false; mensaje: string }> {
  const { config } = obtenerAuth();
  const r = await fetch(`${config.urlApi}/api/v1/invitaciones/consultar`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ token }),
    cache: "no-store",
  });
  const cuerpo = (await r.json().catch(() => null)) as (InvitacionPublica & { error?: { mensaje?: string } }) | null;
  if (r.ok && cuerpo) return { ok: true, datos: cuerpo };
  return { ok: false, mensaje: cuerpo?.error?.mensaje ?? "Esta invitación ya no sirve. Pídele a quien te invitó que la reenvíe." };
}

async function recordar(token: string, destino: string) {
  "use server";
  (await cookies()).set(COOKIE_INVITACION, token, { httpOnly: true, sameSite: "lax", maxAge: 7 * 24 * 3600, path: "/" });
  redirect(destino);
}

/** La persona no quiere unirse ahora: se olvida el enlace en este navegador (la invitación sigue vigente en su correo). */
async function seguirSinUnirme() {
  "use server";
  (await cookies()).delete(COOKIE_INVITACION);
  redirect("/crear-empresa");
}

async function unirme(token: string) {
  "use server";
  const r = await llamarApi<{ empresa_id: string }>("/api/v1/invitaciones/aceptar", { metodo: "POST", cuerpo: { token }, idempotencia: randomUUID() });
  if (!r.ok) redirect(`/invitacion/${token}?error=${encodeURIComponent(r.error.mensaje)}`);
  const galletas = await cookies();
  galletas.delete(COOKIE_INVITACION);
  const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: r.datos.empresa_id }, cabeceras: new Headers(await headers()) });
  if (activa.ok) copiarCookies(activa, galletas);
  redirect("/inicio?bienvenida=1");
}

export default async function Invitacion({ params, searchParams }: { params: Promise<{ token: string }>; searchParams: Promise<{ error?: string }> }) {
  const { token } = await params;
  const { error } = await searchParams;
  const invitacion = /^[A-Za-z0-9_-]+$/.test(token) ? await consultar(token) : { ok: false as const, mensaje: "El enlace no es válido." };
  if (!invitacion.ok) {
    return (
      <>
        <h1>La invitación no sirve</h1>
        <p>{invitacion.mensaje}</p>
        <Link href="/entrar">Ir a entrar</Link>
      </>
    );
  }
  const i = invitacion.datos;
  const sesion = await sesionActual();
  const otraCuenta = sesion && sesion.correo.toLowerCase() !== i.correo.toLowerCase();
  return (
    <>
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
      {sesion && !otraCuenta && (
        <div className="form-col">
          <form action={unirme.bind(null, token)}>
            <button className="btn" type="submit">
              Unirme a {i.empresa_nombre}
            </button>
          </form>
          <form action={seguirSinUnirme}>
            <button className="link-boton" type="submit">
              Ahora no, seguir sin unirme
            </button>
          </form>
        </div>
      )}
      {otraCuenta && (
        <div className="aviso alerta" role="status">
          <p>Entraste como {sesion.correo}, pero la invitación es para {i.correo}. Cierra tu sesión y entra con ese correo.</p>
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
    </>
  );
}
