import "./globals.css";

import type { Metadata, Viewport } from "next";
import { Bricolage_Grotesque, IBM_Plex_Sans } from "next/font/google";
import { headers } from "next/headers";
import type { ReactNode } from "react";

import { RegistroServiceWorker } from "../componentes/app/RegistroServiceWorker";
import { textoFranja, textoPie } from "../lib/ambiente";
import { leerConfiguracionWeb, METAS_CONFIGURACION } from "../lib/configuracion";
import { CABECERA_SOLICITUD, META_SOLICITUD, nuevaSolicitud } from "../lib/monitoreo";

// Tipografía del sistema visual (docs/diseno/sistema-visual.md). `next/font` baja las fuentes al construir y las sirve la
// propia web, así que la política de seguridad no cambia. Cada una deja una variable CSS que `globals.css` conecta a
// `--fuente-marca` y `--fuente`; el resto de la web solo usa esas dos.
const fuenteMarca = Bricolage_Grotesque({ subsets: ["latin"], axes: ["opsz"], display: "swap", variable: "--tipo-marca" });
const fuenteTexto = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600", "700"], display: "swap", variable: "--tipo-texto" });

export const metadata: Metadata = {
  // Una página con `title: "Sugerencias"` sale como «Sugerencias · Abasto»; sin título propio, el de la portada.
  title: { template: "%s · Abasto", default: "Abasto · Tu comprador digital" },
  description: "Abasto, tu comprador digital: calcula qué comprar, cuánto y cuándo, arma las órdenes de compra y espera tu «dale».",
  icons: { icon: "/marca/favicon.png", apple: "/iconos/apple-touch-icon.png" },
  // App instalable (proto/pwa): en iPhone, abierta desde el ícono, se ve sin la barra de Safari y con el nombre corto.
  appleWebApp: { capable: true, title: "Abasto", statusBarStyle: "default" },
  formatDetection: { telephone: false },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#0E5A74",
};

export default async function LayoutRaiz({ children }: { children: ReactNode }) {
  // Leer las cabeceras vuelve dinámica toda la web, que es lo que pide el nonce de la política de seguridad: cada
  // petición lleva el suyo. Debe ir antes de leer la configuración, que no existe cuando `next build` construye.
  const cabeceras = await headers();
  // Sin configuración la web no sirve ninguna pantalla (06 RF-SEG-014.CA4).
  const configuracion = leerConfiguracionWeb(process.env);
  const solicitud = cabeceras.get(CABECERA_SOLICITUD) ?? nuevaSolicitud();
  const franja = textoFranja(configuracion.ambiente);

  return (
    <html lang="es-CL" className={`${fuenteMarca.variable} ${fuenteTexto.variable}`}>
      <head>
        <meta name={META_SOLICITUD} content={solicitud} />
        <meta name={METAS_CONFIGURACION.ambiente} content={configuracion.ambiente} />
        <meta name={METAS_CONFIGURACION.version} content={configuracion.version} />
        {configuracion.sentryDsn && <meta name={METAS_CONFIGURACION.sentryDsn} content={configuracion.sentryDsn} />}
      </head>
      <body>
        {franja && <div className="franja">{franja}</div>}
        <div className="raiz">{children}</div>
        <footer>{textoPie(configuracion.version)}</footer>
        <RegistroServiceWorker />
      </body>
    </html>
  );
}
