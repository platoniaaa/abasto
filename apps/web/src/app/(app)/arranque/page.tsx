import { AvisoInvitacion } from "../../../componentes/acceso/AvisoInvitacion";
import { llamarApi } from "../../../lib/api";
import type { MisCanalesDatos } from "../abastin/MisCanales";
import { Conversacion } from "./Conversacion";

type Arranque = { estado: string; respuestas: Record<string, Record<string, string | number>> };

export default async function PaginaArranque({ searchParams }: { searchParams: Promise<{ aviso?: string }> }) {
  const { aviso } = await searchParams;
  const [r, resumen, canales] = await Promise.all([
    llamarApi<Arranque>("/api/v1/onboarding"),
    llamarApi<{ empresa: string }>("/api/v1/cargas/resumen"),
    llamarApi<MisCanalesDatos>("/api/v1/abastin/mis_canales"),
  ]);
  if (!r.ok) return <div className="aviso error"><p>{r.error.mensaje}</p></div>;
  // B10: el paso «Conecta tu WhatsApp» aparece al final si el plan lo incluye, la persona aprueba pedidos y todavía no lo conectó.
  const ofrecerWhatsapp =
    canales.ok && canales.datos.whatsapp_disponible && canales.datos.aprueba && !canales.datos.canales.some((c) => c.canal === "whatsapp" && c.verificado);
  return (
    <>
      <AvisoInvitacion aviso={aviso} />
      <Conversacion respuestas={r.datos.respuestas} empresa={resumen.ok ? resumen.datos.empresa : null} ofrecerWhatsapp={ofrecerWhatsapp} />
    </>
  );
}
