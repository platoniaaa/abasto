// El enlace de aprobación que Abastín manda por correo o WhatsApp (05 §3.15.2). Pide la sesión de la persona: la API comprueba
// su permiso de aprobar, que sea aprobadora y que el enlace siga vigente, sea de su empresa y no se haya usado.
import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { textoBotonAprobar } from "../../../../lib/planes";
import { planIncluye } from "../../../../lib/rol";

import { responderEnlace } from "../../abastin/acciones";

export const metadata: Metadata = { title: "Propuesta de Abastín" };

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
        <h1>Propuesta de Abastín</h1>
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
        <h1>Propuesta de Abastín</h1>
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
  const envia = await planIncluye("envio_pedidos_proveedor");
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
            <button className="btn" type="submit">{textoBotonAprobar(envia)}</button>
          </form>
          <form action={responderEnlace.bind(null, token, "no", via, destino)}>
            <button className="btn sec2" type="submit">No, descartar</button>
          </form>
        </div>
      </section>
    </>
  );
}
