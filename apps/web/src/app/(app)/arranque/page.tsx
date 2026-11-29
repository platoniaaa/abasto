import "./bienvenida.css";

import type { Metadata } from "next";

import { AvisoInvitacion } from "../../../componentes/acceso/AvisoInvitacion";
import { MarcoAlta } from "../../../componentes/alta/MarcoAlta";
import { llamarApi } from "../../../lib/api";
import { reportarYSeguir } from "../../../lib/reportar";
import { empezar } from "./acciones";
import { Bienvenida } from "./Bienvenida";
import { RESPUESTAS_BIENVENIDA } from "./catalogo";

export const metadata: Metadata = { title: "Bienvenida" };

type Arranque = { estado: string; respuestas: Record<string, Record<string, string | number>> };

/** Lo que ya respondió, si vuelve: por OB15 (lo que cambia el cálculo) y, si eligió «No lo sé todavía», nada marcado. */
function dolorRespondido(respuestas: Arranque["respuestas"]): string {
  const nivel = String(respuestas.OB15?.nivel_servicio ?? "");
  return RESPUESTAS_BIENVENIDA.find((r) => r.nivel !== null && r.nivel === nivel)?.valor ?? "";
}

/**
 * La bienvenida, el último paso del alta (05 §3.2 desde el rediseño del 28-11-2026): una sola pregunta y a Inicio. Las demás del
 * arranque se responden cuando la persona quiera, en Configuración. Si la API no responde, la pantalla sale igual: la pregunta
 * no depende de nada que haya que leer.
 */
export default async function PaginaArranque({ searchParams }: { searchParams: Promise<{ aviso?: string }> }) {
  const { aviso } = await searchParams;
  const [empresa, arranque] = await Promise.all([
    llamarApi<{ nombre_fantasia: string; rubro?: string | null }>("/api/v1/empresa").catch(reportarYSeguir),
    llamarApi<Arranque>("/api/v1/onboarding").catch(reportarYSeguir),
  ]);
  return (
    <MarcoAlta paso={3} panel={null}>
      <AvisoInvitacion aviso={aviso} />
      <Bienvenida
        empresa={empresa?.ok ? empresa.datos.nombre_fantasia : null}
        dolor={arranque?.ok ? dolorRespondido(arranque.datos.respuestas) : ""}
        // Si el alta no alcanzó a guardar el rubro (falló la red al abrir la empresa), se pregunta aquí: el cálculo parte de él.
        pedirRubro={empresa?.ok === true && !empresa.datos.rubro}
        accion={empezar}
      />
    </MarcoAlta>
  );
}
