import Link from "next/link";

/** La marca de la barra lateral y de las páginas públicas: lleva al inicio. */
export function Marca({ href = "/inicio", clara = false }: { href?: string; clara?: boolean }) {
  return (
    <Link href={href} className={clara ? "marca marca--clara" : "marca"} aria-label="abasto, ir al inicio">
      <span className="simbolo" aria-hidden="true">
        a
      </span>
      <span className="wordmark" aria-hidden="true">
        abasto
      </span>
    </Link>
  );
}
