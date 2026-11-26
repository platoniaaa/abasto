import "./portada.css";

import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Portada } from "../componentes/portada/Portada";
import { llamarApiPublica } from "../lib/api";
import { sesionActual } from "../lib/auth/sesion";
import type { Precios } from "../lib/planes";

export const metadata: Metadata = {
  title: "Abasto · Tu comprador digital",
  description: "Abasto, tu comprador digital: calcula qué comprar, cuánto y cuándo con tus ventas, tu stock y tus proveedores, y Abastín arma el pedido y te pide aprobación (con Premium, también lo envía). Gratis para siempre, sin medio de pago.",
};

/** "/": con sesión sigue llevando a la app, como antes; sin sesión muestra la portada pública. */
export default async function Inicio() {
  if (await sesionActual()) redirect("/inicio");
  const r = await llamarApiPublica<{ precios: Precios }>("/api/v1/precios");
  return <Portada precios={r?.precios ?? null} />;
}
