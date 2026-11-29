import "./AyudaWhatsApp.css";

import { MessageCircle } from "lucide-react";

import { enlaceWhatsApp } from "../lib/ayuda";

export interface PropiedadesAyudaWhatsApp {
  /** Con qué parte la conversación. Un texto genérico de la pantalla, sin datos de la persona. */
  mensaje?: string;
  /** Lo que dice el enlace. */
  texto?: string;
}

/**
 * La salida cuando alguien se queda trabado: un enlace que abre WhatsApp con el mensaje ya escrito. Componente de servidor:
 * lee `ABASTO_WHATSAPP_AYUDA` y, si no está, no pinta nada. Abre en otra pestaña para no perder lo que la persona iba llenando.
 */
export function AyudaWhatsApp({ mensaje, texto = "¿Necesitas ayuda? Escríbenos por WhatsApp" }: PropiedadesAyudaWhatsApp) {
  const enlace = enlaceWhatsApp(mensaje);
  if (enlace === null) return null;
  return (
    <a className="ayuda-whatsapp" href={enlace} target="_blank" rel="noopener noreferrer">
      <MessageCircle size={20} strokeWidth={1.75} aria-hidden="true" />
      <span className="ayuda-whatsapp__texto">{texto}</span>
      <span className="oculto-visual"> (se abre en otra pestaña)</span>
    </a>
  );
}
