"use client";

// «Conectar mi WhatsApp» con un toque (B10): un enlace wa.me con el mensaje ya escrito (un código de un solo uso, 15 minutos) y
// su QR para escanear desde el computador. La persona solo aprieta «Enviar» en WhatsApp: Meta nos da su número real y queda
// verificado. No hace falta cuenta de Meta: Abastín es un solo número de WhatsApp de Abasto para todas las empresas.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useActionState } from "react";

import { CampoCodigo } from "../../CampoCodigo";

import { type EstadoEnlace, pedirEnlaceWhatsapp } from "./acciones_canales";

const INICIAL: EstadoEnlace = {};

function horaCl(iso: string): string {
  return new Date(iso).toLocaleTimeString("es-CL", { timeZone: "America/Santiago", hour: "2-digit", minute: "2-digit" });
}

export function ConectarWhatsapp({ conectado, id = "cw" }: { conectado: boolean; id?: string }) {
  const [estado, pedir, pidiendo] = useActionState(pedirEnlaceWhatsapp, INICIAL);
  const router = useRouter();
  const enlace = estado.enlace;
  return (
    <div className="form-col conectar-whatsapp">
      {!enlace && (
        <form className="form-col" action={pedir}>
          <CampoCodigo id={`${id}-codigo`} ayuda="Si tienes segunda clave, tu código: conectar WhatsApp es una acción delicada." />
          <button className="btn" type="submit" disabled={pidiendo}>
            {conectado ? "Conectar otro número" : "Conectar mi WhatsApp"}
          </button>
        </form>
      )}
      {estado.error && (
        <div className="aviso error" role="alert">
          {estado.error}
        </div>
      )}
      {enlace && (
        <div className="tarjeta qr-whatsapp" role="status">
          <p>
            <strong>Desde el celular:</strong> aprieta el botón y envía el mensaje que queda escrito en WhatsApp. <strong>Desde el
            computador:</strong> escanea el código con la cámara del celular.
          </p>
          <div className="acciones-fila">
            <a className="btn" id={`${id}-abrir`} href={enlace.url} target="_blank" rel="noopener noreferrer">
              Abrir WhatsApp
            </a>
            {enlace.simulado && (
              <Link className="btn sec2" href={`/dev/whatsapp?texto=${encodeURIComponent(enlace.texto)}`}>
                Simular el mensaje (solo local)
              </Link>
            )}
          </div>
          <svg className="qr" viewBox={enlace.qr.vista} width="200" height="200" role="img" aria-label="Código QR para conectar WhatsApp" shapeRendering="crispEdges">
            <rect width="100%" height="100%" fill="#fff" />
            <path d={enlace.qr.trazo} fill="#000" />
          </svg>
          <p className="sec">
            El mensaje es <code id={`${id}-texto`}>{enlace.texto}</code>. Sirve una sola vez y vence a las {horaCl(enlace.venceEn)}.
            No lo compartas: quien lo envíe conecta su número a tu cuenta.
          </p>
          <button className="btn sec2" type="button" onClick={() => router.refresh()}>
            Ya lo envié
          </button>
        </div>
      )}
    </div>
  );
}
