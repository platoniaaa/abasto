import "../maqueta.css";

import Link from "next/link";
import type { ReactNode } from "react";

/** Las pantallas de entrada, con el fondo y la tarjeta de la maqueta. */
export default function LayoutAcceso({ children }: { children: ReactNode }) {
  return (
    <div className="login-fondo">
      <main id="contenido" className="login" tabIndex={-1}>
        {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
        <img className="login-logo" src="/marca/abasto-logo-horizontal-petroleo.png" alt="abasto" width={720} height={152} />
        <div className="tarjeta">{children}</div>
        <p className="sec mt" >
          <Link href="/terminos">Términos de servicio</Link> · <Link href="/privacidad">Política de privacidad</Link>
        </p>
      </main>
    </div>
  );
}
