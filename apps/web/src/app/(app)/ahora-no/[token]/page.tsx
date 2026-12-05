// El enlace «Ahora no» del correo de Abasto (05 RF-ABA-152). Pide la sesión de la persona: la API comprueba que la pregunta sea
// suya, de su empresa, que el enlace no se haya usado y que no haya vencido. La orden no cambia: Abasto no vuelve a preguntar
// por ella hoy y el motivo queda guardado.
import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { tomarAviso } from "../../../../lib/aviso_pagina";

import { responderAhoraNo } from "../../abastin/acciones";
import { FormAhoraNo } from "../../abastin/Preguntas";

export const metadata: Metadata = { title: "Ahora no" };

type Enlace = { orden_id: string; numero: number; proveedor: string; texto: string };

function Volver() {
  return (
    <p>
      <Link className="btn sec2" href="/inicio">Ir a Inicio</Link>
    </p>
  );
}

export default async function AhoraNoPorEnlace({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const { error, ok } = await tomarAviso(`/ahora-no/${token}`); // lo deja la acción en una cookie, nunca la dirección
  if (ok) {
    return (
      <>
        <h1>Ahora no</h1>
        <Aviso variante="exito">{ok}</Aviso>
        <Volver />
      </>
    );
  }
  const r = await llamarApi<Enlace>("/api/v1/abastin/ahora_no/enlace", { metodo: "POST", cuerpo: { token } });
  if (!r.ok) {
    return (
      <>
        <h1>Ahora no</h1>
        <Aviso variante="error">{error ?? r.error.mensaje}</Aviso>
        <Volver />
      </>
    );
  }
  const e = r.datos;
  return (
    <>
      <h1>OC N° {e.numero} a {e.proveedor}</h1>
      {error && <Aviso variante="error">{error}</Aviso>}
      <section className="tarjeta destacada">
        <p><strong>{e.texto}</strong></p>
        <p className="sec">
          Si hoy no, cuéntame por qué (es opcional). La orden queda igual y no te vuelvo a preguntar por ella hoy.{" "}
          <Link href={`/ordenes/${e.orden_id}`}>Ver el detalle de la OC</Link>
        </p>
        <FormAhoraNo id="ahora-no" accion={responderAhoraNo.bind(null, token)} />
      </section>
    </>
  );
}
