// El enlace de aprobación que Abasto manda por correo o WhatsApp (05 §3.15.2). Pide la sesión de la persona: la API comprueba
// que pueda abrirlo (aprobadora, o encargada de compras o su reemplazo) y que el enlace siga vigente, sea de su empresa y no se
// haya usado. «Ahora no» no descarta la orden (05 RF-ABA-146 y 152): descartar queda en la bandeja de la app.
import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { textoBotonAprobar } from "../../../../lib/planes";
import { planIncluye, puedo } from "../../../../lib/rol";

import { responderEnlace } from "../../abastin/acciones";
import { BOTON_AHORA_NO, BOTON_DALE_COMPRADOR } from "../../abastin/companero";
import { FormAhoraNo } from "../../abastin/Preguntas";

export const metadata: Metadata = { title: "Propuesta de Abasto" };

type Enlace = { orden_id: string; numero: number; proveedor: string; monto_texto: string };

export default async function AprobarPorEnlace({
  params,
  searchParams,
}: {
  params: Promise<{ token: string }>;
  searchParams: Promise<{ error?: string; ok?: string; canal?: string }>;
}) {
  const { token } = await params;
  const { error, ok, canal } = await searchParams;
  const via = canal === "whatsapp" ? "whatsapp" : "correo";
  const destino = `/aprobar/${token}`;
  if (ok) {
    return (
      <>
        <h1>Propuesta de Abasto</h1>
        <Aviso variante="exito">{ok}</Aviso>
        <p>
          <Link className="btn sec2" href="/abastin">
            Ir a «Órdenes por aprobar»
          </Link>
        </p>
      </>
    );
  }
  const r = await llamarApi<Enlace>("/api/v1/abastin/aprobacion/enlace", { metodo: "POST", cuerpo: { token } });
  if (!r.ok) {
    return (
      <>
        <h1>Propuesta de Abasto</h1>
        <Aviso variante="error">{error ?? r.error.mensaje}</Aviso>
        <p>
          <Link className="btn sec2" href="/abastin">
            Ir a «Órdenes por aprobar»
          </Link>
        </p>
      </>
    );
  }
  const e = r.datos;
  const [envia, aprueba] = await Promise.all([planIncluye("envio_pedidos_proveedor"), puedo("ordenes_compra.aprobar")]);
  return (
    <>
      <h1>OC N° {e.numero} a {e.proveedor}</h1>
      {error && <Aviso variante="error">{error}</Aviso>}
      <section className="tarjeta destacada">
        <p>
          Abasto calculó esta orden por {e.monto_texto} y te la traigo.{" "}
          {envia
            ? "Si respondes «dale», queda aprobada y sale al proveedor por su canal: correo, WhatsApp o su portal."
            : "Si respondes «dale», queda aprobada; después la envías tú desde la orden."}
        </p>
        <p className="sec"><Link href={`/ordenes/${e.orden_id}`}>Ver el detalle de la OC</Link></p>
        <div className="acciones-fila">
          <form action={responderEnlace.bind(null, token, "dale", via, destino)}>
            <button className="btn" type="submit">{aprueba ? textoBotonAprobar(envia) : BOTON_DALE_COMPRADOR}</button>
          </form>
          <details>
            <summary className="btn sec2">{BOTON_AHORA_NO}</summary>
            <FormAhoraNo id="ahora-no-enlace" accion={responderEnlace.bind(null, token, "no", via, destino)} />
          </details>
        </div>
      </section>
    </>
  );
}
