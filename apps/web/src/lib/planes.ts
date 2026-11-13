// Los planes que muestra la portada. Los valores son los de 00 §7.2 (los de Pago, todavía propuesta).
// TODO(definitiva): leerlos del catálogo `plan` vigente (00 §5.1) a través de la API, en vez de repetirlos aquí.

export type CodigoPlan = "gratis" | "pago";

export type PlanPublico = {
  codigo: CodigoPlan;
  nombre: string;
  precio: string;
  detallePrecio: string;
  resumen: string;
  incluye: string[];
  accion: { texto: string; href: string };
};

export const PLANES: readonly PlanPublico[] = [
  {
    codigo: "gratis",
    nombre: "Gratis",
    precio: "$0",
    detallePrecio: "al mes, sin medio de pago",
    resumen: "Para un local que quiere dejar de comprar a ojo.",
    incluye: ["1 sucursal", "2 usuarios", "Hasta 5.000 productos", "Abastin con uso acotado al mes"],
    accion: { texto: "Empieza gratis", href: "/registro" },
  },
  {
    codigo: "pago",
    nombre: "Pago",
    precio: "A conversar",
    detallePrecio: "según tu operación",
    resumen: "Para la pyme con varias sucursales y una bodega que las abastece.",
    incluye: [
      "Hasta 16 sucursales, con bodega central y traslados entre ellas",
      "30 usuarios",
      "Hasta 50.000 productos",
      "Abastin de forma permanente",
    ],
    accion: { texto: "Hablemos", href: "/registro?plan=pago" },
  },
];

/** El plan que alguien eligió en la portada, si es uno conocido. */
export function planElegido(valor: string | undefined | null): CodigoPlan | null {
  return valor === "gratis" || valor === "pago" ? valor : null;
}

/** Galleta que recuerda, entre el registro y el alta de la empresa, que la persona eligió "Hablemos" del plan Pago. */
export const COOKIE_PLAN_INTERES = "abasto_plan_interes";
