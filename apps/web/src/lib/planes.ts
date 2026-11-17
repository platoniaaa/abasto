// Los planes que muestra la portada (00 §7.2, decisión del fundador del 17-11-2026): una prueba de 30 días con todo, y al
// terminarla, dos planes de pago con precio a conversar. La API manda con los límites reales (tabla `plan`).
// TODO(definitiva): leerlos del catálogo `plan` vigente (00 §5.1) a través de la API, en vez de repetirlos aquí.

export type CodigoPlan = "una_sucursal" | "pago";

export type PlanPublico = {
  codigo: CodigoPlan;
  nombre: string;
  precio: string;
  detallePrecio: string;
  resumen: string;
  incluye: string[];
  accion: { texto: string; href: string };
};

/** La prueba: todo completo, sin medio de pago. Los días los fija `configuracion_plataforma.prueba_dias` en la API. */
export const PRUEBA = {
  titulo: "Prueba 30 días gratis",
  detalle: "Con todo: varias sucursales, bodega central, traslados y Abastin. Sin tarjeta.",
  accion: { texto: "Prueba 30 días gratis", href: "/registro" },
} as const;

export const PLANES: readonly PlanPublico[] = [
  {
    codigo: "una_sucursal",
    nombre: "1 sucursal",
    precio: "A conversar",
    detallePrecio: "según tu operación",
    resumen: "Para el local que quiere dejar de comprar a ojo.",
    incluye: ["1 sucursal", "30 usuarios", "Hasta 50.000 productos", "Abastin de forma permanente"],
    accion: { texto: "Prueba 30 días gratis", href: "/registro?plan=una_sucursal" },
  },
  {
    codigo: "pago",
    nombre: "Multisucursal",
    precio: "A conversar",
    detallePrecio: "según tu operación",
    resumen: "Para la pyme con varias sucursales y una bodega que las abastece.",
    incluye: [
      "Hasta 16 sucursales, con bodega central y traslados entre ellas",
      "30 usuarios",
      "Hasta 50.000 productos",
      "Abastin de forma permanente",
    ],
    accion: { texto: "Prueba 30 días gratis", href: "/registro?plan=pago" },
  },
];

export const NOMBRE_PLAN: Record<string, string> = {
  prueba: "Prueba",
  una_sucursal: "1 sucursal",
  pago: "Multisucursal",
  gratis: "Gratis (anterior)",
};

/** El plan que alguien eligió en la portada, si es uno conocido. */
export function planElegido(valor: string | undefined | null): CodigoPlan | null {
  return valor === "una_sucursal" || valor === "pago" ? valor : null;
}

/** Días que faltan para un término (redondeado hacia arriba; 0 si ya pasó). */
export function diasRestantes(venceEn: string, ahora: Date = new Date()): number {
  return Math.max(0, Math.ceil((new Date(venceEn).getTime() - ahora.getTime()) / 86_400_000));
}

/** Galleta que recuerda, entre el registro y el alta de la empresa, qué plan eligió la persona en la portada. */
export const COOKIE_PLAN_INTERES = "abasto_plan_interes";
