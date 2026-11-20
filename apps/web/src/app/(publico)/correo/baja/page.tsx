import "../../../maqueta.css";

import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarBaja } from "../../../../lib/correo_baja";

export const metadata: Metadata = { title: "Dejar de recibir un correo · Abasto", robots: { index: false, follow: false } };

async function aplicar(token: string) {
  "use server";
  const r = await llamarBaja("aplicar", token);
  redirect(`/correo/baja?token=${encodeURIComponent(token)}&${r.ok ? "hecho=1" : `error=${encodeURIComponent(r.mensaje)}`}`);
}

/** GET muestra qué correo opcional se apaga y pide confirmar; el botón aplica la baja. Los correos esenciales no se apagan. */
export default async function BajaCorreo({ searchParams }: { searchParams: Promise<{ token?: string; hecho?: string; error?: string }> }) {
  const { token = "", hecho, error } = await searchParams;
  const r = await llamarBaja("consultar", token);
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
  if (hecho) {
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
