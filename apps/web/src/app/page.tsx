import "./portada.css";

import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Portada } from "../componentes/portada/Portada";
import { llamarApiPublica } from "../lib/api";
import { sesionActual } from "../lib/auth/sesion";
import type { Precios } from "../lib/planes";

export const metadata: Metadata = {
  title: "Abasto, tu comprador digital",
  description:
    "Abasto te dice qué comprar esta semana: calcula con tus ventas y tu stock qué pedir, cuánto y cuándo, y deja cada pedido armado. Gratis para siempre, sin tarjeta.",
};

/** "/": con sesión sigue llevando a la app, como antes; sin sesión muestra la portada pública. */
export default async function Inicio() {
  if (await sesionActual()) redirect("/inicio");
  const r = await llamarApiPublica<{ precios: Precios }>("/api/v1/precios");
  return <Portada precios={r?.precios ?? null} />;
}
