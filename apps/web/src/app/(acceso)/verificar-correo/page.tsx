import { cookies } from "next/headers";
import Link from "next/link";

import { ultimoEnlaceDelBuzon } from "../../../lib/auth/buzon_local";
import { enlaceLocal } from "../../../lib/auth/enlace_local";

export default async function RevisaCorreo() {
  const correo = (await cookies()).get("abasto_correo_pendiente")?.value;
  // Solo local: primero la memoria; si el proceso se reinició, el último correo de verificación del buzón.
  const enlace = correo ? (enlaceLocal(correo) ?? (await ultimoEnlaceDelBuzon(correo))) : null;
  return (
    <>
      <h1>Revisa tu correo</h1>
      <p>Te enviamos un enlace para confirmar tu cuenta. Ábrelo y después entra con tu correo y contraseña.</p>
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
      <p className="sin-margen">
        <Link href="/entrar">Volver a entrar</Link>
      </p>
    </>
  );
}
