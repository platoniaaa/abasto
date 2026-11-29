import "./perfil.css";

import { ShieldCheck } from "lucide-react";
import Link from "next/link";

/**
 * La tarjeta «Segunda clave (opcional)» del perfil. Desde el 28-11-2026 no es obligatoria: se activa cuando la persona quiere, en
 * /segunda-clave. Quien entra con Google sin contraseña también llega ahí, donde se le explica que primero cree una.
 */
export function SegundaClave({ activa, conContrasena }: { activa: boolean; conContrasena: boolean }) {
  return (
    <section className="tarjeta mt perfil-segunda" aria-labelledby="t-segunda-clave">
      <div className="perfil-segunda__cabeza">
        <h2 id="t-segunda-clave">Segunda clave (opcional)</h2>
        {activa && (
          <span className="chip verde">
            <ShieldCheck size={20} strokeWidth={1.75} aria-hidden="true" />
            Activa
          </span>
        )}
      </div>
      {activa ? (
        <p className="sin-margen">Cada vez que entras te pedimos el código de 6 dígitos de tu app, además de tu contraseña.</p>
      ) : (
        <>
          <p>
            Además de tu contraseña, al entrar te pedimos un código que muestra tu celular. Así nadie entra solo con tu contraseña. Toma
            un par de minutos.
          </p>
          {!conContrasena && <p className="sec">Como entras sin contraseña, primero te pediremos crear una.</p>}
          <Link className="btn sec2" href="/segunda-clave">
            Activar segunda clave
          </Link>
        </>
      )}
    </section>
  );
}
