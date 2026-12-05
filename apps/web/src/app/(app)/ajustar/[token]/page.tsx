// «Quiero ajustarla» del correo de Abasto (05 RF-ABA-152). Usa el mismo enlace de un solo uso de la pregunta que «Ahora no»: la
// API comprueba que la pregunta sea de la persona, de su empresa, que el enlace no se haya usado ni vencido, y anota la respuesta.
// Así Abasto no vuelve a preguntar mañana como si nadie hubiera respondido. Después abre el borrador para ajustarlo. La orden no
// cambia con esto.
import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";

export const metadata: Metadata = { title: "Quiero ajustarla" };

export default async function AjustarPorEnlace({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const r = await llamarApi<{ orden_id: string }>("/api/v1/abastin/ajustar/responder", { metodo: "POST", cuerpo: { token } });
  if (r.ok) redirect(`/ordenes/${r.datos.orden_id}`);
  return (
    <>
      <h1>Quiero ajustarla</h1>
      <Aviso variante="error">{r.error.mensaje}</Aviso>
      <p>
        <Link className="btn sec2" href="/inicio">Ir a Inicio</Link>
      </p>
    </>
  );
}
