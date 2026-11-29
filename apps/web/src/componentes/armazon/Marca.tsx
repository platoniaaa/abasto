import Link from "next/link";

/** La marca de las páginas públicas: el logo, que lleva al inicio. Va sobre petróleo-noche, así que siempre es el de color crema. */
export function Marca({ href = "/inicio", clara = false }: { href?: string; clara?: boolean }) {
  return (
    <Link href={href} className={clara ? "marca marca--clara" : "marca"} aria-label="abasto, ir al inicio">
      {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
      <img src="/marca/abasto-logo-horizontal-crema.png" alt="" width={720} height={152} />
    </Link>
  );
}
