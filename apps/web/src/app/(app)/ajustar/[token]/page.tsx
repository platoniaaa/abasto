// «Quiero ajustarla» del correo de Abasto (05 RF-ABA-152). Usa el mismo enlace de un solo uso de la pregunta que «Ahora no».
// Abrir la página solo lee la pregunta (como «Ahora no»): lo que anota la respuesta y gasta el enlace es el botón, que corre la
// acción `ajustarPorEnlace`. Así un navegador que precarga el enlace, o abrirlo dos veces, no lo quema. La API comprueba que la
// pregunta sea de la persona, de su empresa y que el enlace no se haya usado ni vencido. La orden no cambia con esto.
import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { tomarAviso } from "../../../../lib/aviso_pagina";

import { ajustarPorEnlace } from "../../abastin/acciones";

export const metadata: Metadata = { title: "Quiero ajustarla" };

type Enlace = { orden_id: string; numero: number; proveedor: string; texto: string };

export default async function AjustarPorEnlace({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const { error } = await tomarAviso(`/ajustar/${token}`); // lo deja la acción en una cookie, nunca la dirección
  const r = await llamarApi<Enlace>("/api/v1/abastin/ahora_no/enlace", { metodo: "POST", cuerpo: { token } });
  if (!r.ok) {
    return (
      <>
        <h1>Quiero ajustarla</h1>
        <Aviso variante="error">{error ?? r.error.mensaje}</Aviso>
        <p>
          <Link className="btn sec2" href="/inicio">Ir a Inicio</Link>
        </p>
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
          Abre el borrador para ajustarlo. La orden queda igual hasta que la cambies y Abasto no vuelve a preguntarte por ella hoy.{" "}
          <Link href={`/ordenes/${e.orden_id}`}>Ver el detalle de la OC</Link>
        </p>
        <form action={ajustarPorEnlace.bind(null, token)}>
          <button className="btn" type="submit">Abrir el borrador para ajustarla</button>
        </form>
      </section>
    </>
  );
}
