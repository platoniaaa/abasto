// Los planes como los cuenta la portada: más cortos que en `/plan`. Los precios de los pagados salen de la API, nunca de aquí.

import type { CodigoPlan, Precios } from "../../lib/planes";

export type PlanPortada = {
  nombre: string;
  precio: string;
  /** Lo que va más chico al lado del precio: «al mes más IVA». */
  periodo: string | null;
  condiciones: string[];
  para: string;
  incluye: string[];
  accion: { texto: string; href: string };
  destacado: boolean;
};

const uf = (n: number) => `${n.toLocaleString("es-CL", { maximumFractionDigits: 2 })} UF`;

/** El precio de un plan pagado y sus condiciones, desde la configuración. Sin ella, la portada no inventa un monto. */
function precioDe(precios: Precios | null, codigo: CodigoPlan): Pick<PlanPortada, "precio" | "periodo" | "condiciones"> {
  const p = precios?.planes[codigo];
  if (!precios || !p) return { precio: "Precio en UF", periodo: null, condiciones: ["Consúltanos el valor vigente."] };
  if (p.mensual_uf === null) return { precio: "A conversar", periodo: null, condiciones: ["Puesta en marcha acompañada."] };
  const condiciones: string[] = [];
  if (p.puesta_en_marcha_uf > 0) {
    condiciones.push(`Puesta en marcha de ${uf(p.puesta_en_marcha_uf)}.`);
    if (p.puesta_en_marcha_gratis_anual) condiciones.push("Sin costo con contrato anual.");
  } else {
    condiciones.push("Puesta en marcha sin costo.");
  }
  if (p.sucursal_adicional_uf) condiciones.push(`Más ${uf(p.sucursal_adicional_uf)} por sucursal adicional.`);
  return { precio: uf(p.mensual_uf), periodo: precios.iva_incluido ? "al mes, IVA incluido" : "al mes más IVA", condiciones };
}

export function planesPortada(precios: Precios | null): PlanPortada[] {
  return [
    {
      nombre: "Gratis",
      precio: "$0",
      periodo: "al mes",
      condiciones: ["Sin tarjeta ni fecha de término."],
      para: "Para un local que trabaja con planillas.",
      incluye: [
        "Hasta 4 cargas de Excel o CSV al mes.",
        "100 mensajes al mes con Abasto.",
        "Hasta 5.000 productos y 10 proveedores.",
        "Abasto prepara la orden. Tú la apruebas y la envías.",
      ],
      accion: { texto: "Empezar gratis", href: "/registro" },
      destacado: false,
    },
    {
      nombre: "Premium",
      ...precioDe(precios, "pago"),
      para: "Para equipos que quieren integrar su sistema de ventas y stock.",
      incluye: [
        "Nuestro equipo hace la conexión.",
        "Hasta 30 usuarios y 50.000 productos.",
        "Proveedores sin límite.",
        "Abasto envía la orden al proveedor después de tu aprobación.",
      ],
      accion: { texto: "Contratar Premium", href: "/registro?plan=pago" },
      destacado: true,
    },
    {
      nombre: "Corporativo",
      ...precioDe(precios, "corporativo"),
      para: "Para empresas que necesitan definir el alcance con nuestro equipo.",
      incluye: [
        "Integramos las ventas y el stock de tu sistema.",
        "Acordamos cuántos usuarios y productos incluir.",
        "Proveedores sin límite.",
        "Abasto envía la orden una vez que la apruebas.",
      ],
      accion: { texto: "Cotizar Corporativo", href: "/registro?plan=corporativo" },
      destacado: false,
    },
  ];
}
