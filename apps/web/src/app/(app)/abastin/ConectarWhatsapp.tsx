"use client";

// «Conectar mi WhatsApp» con un toque (B10): un enlace wa.me con el mensaje ya escrito (un código de un solo uso, 5 minutos) y
// su QR para escanear desde el computador. La persona solo aprieta «Enviar» en WhatsApp y Meta nos da su número real. No hace
// falta cuenta de Meta: Abastín es un solo número de WhatsApp de Abasto para todas las empresas.
// Revisión de seguridad (21-11-2026): el número que manda el código no queda conectado hasta que la persona, en esta misma
// sesión, responde «¿Este es tu número? +56 9 **** 1234» con «Sí, es mi número» (o «No, no fui yo», que lo descarta).
import Link from "next/link";
import { useActionState } from "react";

import { CampoCodigo } from "../../CampoCodigo";

import {
  type EstadoEnlace,
  type EstadoRespuestaEnlace,
  type EstadoRevision,
  pedirEnlaceWhatsapp,
  responderEnlaceWhatsapp,
  revisarEnlaceWhatsapp,
} from "./acciones_canales";

const INICIAL: EstadoEnlace = {};
const SIN_RESPUESTA: EstadoRespuestaEnlace = {};

function horaCl(iso: string): string {
  return new Date(iso).toLocaleTimeString("es-CL", { timeZone: "America/Santiago", hour: "2-digit", minute: "2-digit" });
}

export function ConectarWhatsapp({ conectado, id = "cw", porConfirmar = null }: { conectado: boolean; id?: string; porConfirmar?: string | null }) {
  const [estado, pedir, pidiendo] = useActionState(pedirEnlaceWhatsapp, INICIAL);
  const inicialRevision: EstadoRevision = porConfirmar ? { porConfirmar } : {};
  const [revision, revisar, revisando] = useActionState(revisarEnlaceWhatsapp, inicialRevision);
  const [respuesta, responder, respondiendo] = useActionState(responderEnlaceWhatsapp, SIN_RESPUESTA);
  const enlace = estado.enlace;

  if (respuesta.mensaje)
    return (
      <div className="aviso exito" role="status" id={`${id}-respuesta`}>
        {respuesta.mensaje}
      </div>
    );
  if (revision.porConfirmar)
    return (
      <div className="tarjeta form-col confirmar-whatsapp" role="group" aria-labelledby={`${id}-pregunta`}>
        <p id={`${id}-pregunta`}>
          ¿Este es tu número? <strong id={`${id}-por-confirmar`}>{revision.porConfirmar}</strong>
        </p>
        <p className="sec">
          Llegó tu código desde este WhatsApp. Si no lo mandaste tú, alguien vio tu código: responde «No» y no queda conectado.
        </p>
        {respuesta.error && (
          <div className="aviso error" role="alert">
            {respuesta.error}
          </div>
        )}
        <form className="acciones-fila" action={responder}>
          <button className="btn" type="submit" name="es_mio" value="si" disabled={respondiendo}>
            Sí, es mi número
          </button>
          <button className="btn sec2" type="submit" name="es_mio" value="no" disabled={respondiendo}>
            No, no fui yo
          </button>
        </form>
      </div>
    );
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
            Después de enviarlo, vuelve aquí y confirma que es tu número.
          </p>
          {revision.aviso && (
            <div className="aviso" role="status">
              {revision.aviso}
            </div>
          )}
          <form action={revisar}>
            <button className="btn sec2" type="submit" disabled={revisando}>
              Ya lo envié
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
