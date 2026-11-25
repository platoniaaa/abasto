import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { PaginaVersion } from "../../../../componentes/legal/PaginaVersion";
import { VERSIONES, VERSIONES_ANTERIORES } from "../../../../legal/versiones";

export const metadata: Metadata = { title: "Textos legales anteriores · Abasto" };

export default async function VersionLegal({ params }: { params: Promise<{ version: string }> }) {
  const { version } = await params;
  if (!VERSIONES_ANTERIORES.includes(version)) notFound();
  return <PaginaVersion texto={VERSIONES[version]} />;
}
