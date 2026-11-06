import { llamarApi } from "../../../lib/api";
import { Conversacion } from "./Conversacion";

type Arranque = { estado: string; respuestas: Record<string, Record<string, string | number>> };

export default async function PaginaArranque() {
  const [r, resumen] = await Promise.all([llamarApi<Arranque>("/api/v1/onboarding"), llamarApi<{ empresa: string }>("/api/v1/cargas/resumen")]);
  if (!r.ok) return <div className="aviso error"><p>{r.error.mensaje}</p></div>;
  return <Conversacion respuestas={r.datos.respuestas} empresa={resumen.ok ? resumen.datos.empresa : "tu empresa"} />;
}
