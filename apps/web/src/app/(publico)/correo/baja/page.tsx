import "../../../maqueta.css";

import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { errorDeBaja, llamarBaja } from "../../../../lib/correo_baja";

/** Segundos de la función en Vercel: deja esperar a que la API despierte (`PLAZO_PAGINA_MS`). */
export const maxDuration = 60;

export const metadata: Metadata = { title: "Dejar de recibir un correo · Abasto", robots: { index: false, follow: false } };

async function aplicar(token: string) {
  "use server";
  const r = await llamarBaja("aplicar", token);
  // Sin texto en la URL: al volver, la consulta lee de la base si ya no lo recibe; un error va como código (`errorDeBaja`).
  redirect(`/correo/baja?token=${encodeURIComponent(token)}${r.ok ? "" : "&error=1"}`);
}

/**
 * GET muestra qué correo opcional se apaga y pide confirmar; el botón aplica la baja. Los correos esenciales no se apagan.
 * «Listo» sale de la consulta (la persona ya no recibe la categoría), nunca de un parámetro de la URL, y el error es un código.
 */
export default async function BajaCorreo({ searchParams }: { searchParams: Promise<{ token?: string; error?: string }> }) {
  const { token = "", error: codigoError } = await searchParams;
  const r = await llamarBaja("consultar", token);
  const error = errorDeBaja(codigoError);
  if (!r.ok) {
    return (
      <>
        <h1>Este enlace no sirve</h1>
        <p>{r.mensaje}</p>
        <p className="sec">
          <Link href="/perfil">Ir a mi perfil</Link>
        </p>
      </>
    );
  }
  if (!r.activo) {
    return (
      <>
        <h1>Listo</h1>
        <Aviso variante="exito">Ya no te mandaremos «{r.nombre}».</Aviso>
        <p className="sec">
          Los correos de tu cuenta, seguridad, pagos y órdenes siguen llegando. Puedes volver a activarlo en <Link href="/perfil">tu perfil</Link>.
        </p>
      </>
    );
  }
  return (
    <>
      <h1>¿Dejar de recibir este correo?</h1>
      {error && <Aviso variante="error">{error}</Aviso>}
      <form className="tarjeta mt" action={aplicar.bind(null, token)}>
        <p>{r.mensaje}</p>
        <p className="sec">Solo se apaga este tipo de correo. Los de tu cuenta, seguridad, pagos y órdenes siempre llegan.</p>
        <button className="btn" type="submit">
          Sí, dejar de recibirlo
        </button>
      </form>
    </>
  );
}
