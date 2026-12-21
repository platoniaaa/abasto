import "./portada.css";

import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import { redirect } from "next/navigation";

import { Portada } from "../componentes/portada/Portada";
import { llamarApiPublica } from "../lib/api";
import { sesionActual } from "../lib/auth/sesion";
import type { Precios } from "../lib/planes";

// La letra de los títulos de la portada. Solo la baja esta página; el texto usa la del resto del sitio.
const fuentePortada = Inter({ subsets: ["latin"], weight: "700", display: "swap", variable: "--tipo-portada" });

export const metadata: Metadata = {
  title: "Abasto · Tu empleado digital de compras",
  description:
    "Abasto revisa tus ventas y tu stock, prepara un pedido por proveedor y te escribe primero por chat. Te explica las cantidades y espera tu aprobación.",
};

/** La barra del navegador del teléfono va en blanco, como la página. Lo demás sale de `layout.tsx`. */
export const viewport: Viewport = { themeColor: "#ffffff" };

/** "/": con sesión sigue llevando a la app, como antes; sin sesión muestra la portada pública. */
export default async function Inicio() {
  if (await sesionActual()) redirect("/inicio");
  const r = await llamarApiPublica<{ precios: Precios }>("/api/v1/precios");
  return <Portada precios={r?.precios ?? null} claseFuente={fuentePortada.variable} />;
}
