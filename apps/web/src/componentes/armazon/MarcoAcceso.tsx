import Link from "next/link";
import type { ReactNode } from "react";

/**
 * El marco de las pantallas de acceso: fondo, logo y pie legal. Admite dos anchos sin que la página cambie nada:
 * por defecto, la hoja angosta sobre la franja petróleo-noche (entrar, recuperar…); si la página usa `MarcoAlta`
 * (clase raíz `marco-alta`), el marco suelta la hoja y sube a 1120 px. Lo decide la hoja de estilos (maqueta.css).
 */
export function MarcoAcceso({ children }: { children: ReactNode }) {
  return (
    <div className="acceso">
      <header className="acceso-cabeza">
        {/* Dos versiones del logo: crema sobre la franja y petróleo sobre el papel del alta. La hoja de estilos muestra una. */}
        {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
        <img className="acceso-logo acceso-logo--claro" src="/marca/abasto-logo-horizontal-crema.png" alt="abasto" width={720} height={152} loading="lazy" />
        {/* eslint-disable-next-line @next/next/no-img-element -- ídem */}
        <img className="acceso-logo acceso-logo--oscuro" src="/marca/abasto-logo-horizontal-petroleo.png" alt="abasto" width={720} height={152} loading="lazy" />
      </header>
      <main id="contenido" className="login acceso-hoja" tabIndex={-1}>
        {children}
      </main>
      <nav className="acceso-pie" aria-label="Documentos legales">
        <Link href="/terminos">Términos de servicio</Link>
        <Link href="/privacidad">Política de privacidad</Link>
      </nav>
    </div>
  );
}
