import { cookies } from "next/headers";
import Link from "next/link";

import { enlaceLocal } from "../../../lib/auth/enlace_local";

export default async function RevisaCorreo() {
  const correo = (await cookies()).get("abasto_correo_pendiente")?.value;
  const enlace = correo ? enlaceLocal(correo) : null;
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
      <p className="sin-margen">
        <Link href="/entrar">Volver a entrar</Link>
      </p>
    </>
  );
}
