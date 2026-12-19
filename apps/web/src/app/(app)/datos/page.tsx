import "./datos.css";

import { llamarApi } from "../../../lib/api";
import { tomarAviso } from "../../../lib/aviso_pagina";
import { type Resumen as ResumenDeCargas, situacionCon } from "../../../lib/ejemplo/cargar";
import { rubroParaEjemplo } from "../../../lib/ejemplo/marca";
import { AVISO_PILOTO_CARGA } from "../../../lib/piloto";
import { puedo } from "../../../lib/rol";
import { fecha } from "../tablero";
import { EjemploEnDatos } from "./EjemploEnDatos";
import { type CargaSinTerminar, SinTerminar } from "./SinTerminar";
import { Subir } from "./Subir";

type Resumen = ResumenDeCargas & { ventas_hasta: string | null; stock_fecha: string | null };

// Cargar el ejemplo y calcular son llamadas que esperan a la API (que en el plan gratis puede estar despertando).
export const maxDuration = 60;

export default async function Datos({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  const r = await llamarApi<Resumen>("/api/v1/cargas/resumen");
  if (!r.ok) return <div className="aviso error"><p>{r.error.mensaje}</p></div>;
  const d = r.datos;
  const [situacion, administra, arranque, abiertas, aviso] = await Promise.all([
    situacionCon(llamarApi, d),
    puedo("proveedores.editar"),
    llamarApi<{ respuestas: Record<string, { rubro?: string }> }>("/api/v1/onboarding"),
    llamarApi<CargaSinTerminar[]>("/api/v1/cargas/previas"),
    tomarAviso("/datos"),
  ]);
  const rubro = rubroParaEjemplo(arranque.ok ? arranque.datos.respuestas.OB01?.rubro : undefined);
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Sube tus datos</h1>
          <p className="sec sin-margen">
            {d.ventas_hasta ? `Ventas hasta el ${fecha(d.ventas_hasta)}. Stock del ${fecha(d.stock_fecha)}.` : "Con cuatro planillas, Abasto te dice qué comprar, cuánto y cuándo."}
          </p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {aviso.error && <div className="aviso error" role="alert"><p>{aviso.error}</p></div>}
      {aviso.ok && <div className="aviso exito" role="status"><p>{aviso.ok}</p></div>}
      <div className="datos-entrada">
        {AVISO_PILOTO_CARGA && <div className="aviso alerta" role="note"><p>{AVISO_PILOTO_CARGA}</p></div>}
        <EjemploEnDatos situacion={situacion} rubro={rubro} administra={administra} />
      </div>
      <SinTerminar cargas={abiertas.ok ? abiertas.datos : []} />
      <Subir cargados={{ proveedores: d.proveedores, productos: d.productos, ventas: d.ventas, stock: d.stock }} />
    </>
  );
}
