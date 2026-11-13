import "./portada.css";

import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Portada } from "../componentes/portada/Portada";
import { sesionActual } from "../lib/auth/sesion";

export const metadata: Metadata = {
  title: "Abasto · Qué comprar, cuánto y cuándo",
  description: "Abasto revisa tus ventas, tu stock y tus proveedores, y le dice a tu pyme qué comprar, cuánto y cuándo, con el porqué de cada número.",
};

/** "/": con sesión sigue llevando a la app, como antes; sin sesión muestra la portada pública. */
export default async function Inicio() {
  if (await sesionActual()) redirect("/inicio");
  return <Portada />;
}
