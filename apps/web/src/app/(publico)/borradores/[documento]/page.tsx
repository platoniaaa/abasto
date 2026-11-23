import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { PaginaBorrador } from "../../../../componentes/legal/PaginaBorrador";
import { BORRADORES, MARCA_BORRADOR } from "../../../../legal/borradores";

// Borradores legales para clientes reales (B10). Públicos para que el abogado los revise, pero fuera de los buscadores.
type Documento = keyof typeof BORRADORES;

const esDocumento = (valor: string): valor is Documento => Object.hasOwn(BORRADORES, valor);

export function generateStaticParams() {
  return Object.keys(BORRADORES).map((documento) => ({ documento }));
}

export async function generateMetadata({ params }: { params: Promise<{ documento: string }> }): Promise<Metadata> {
  const { documento } = await params;
  const titulo = esDocumento(documento) ? BORRADORES[documento].titulo : "Borrador";
  return { title: `${titulo} (${MARCA_BORRADOR}) · Abasto`, robots: { index: false, follow: false } };
}

export default async function Borrador({ params }: { params: Promise<{ documento: string }> }) {
  const { documento } = await params;
  if (!esDocumento(documento)) notFound();
  return <PaginaBorrador documento={BORRADORES[documento]} />;
}
