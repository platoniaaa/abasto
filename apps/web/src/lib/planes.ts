// Los planes que muestra la portada (00 §7.2, decisiones del fundador del 17-11-2026 y del 18-11-2026): una prueba de 30 días
// con todo y, al terminarla, dos planes de pago con precio visible en UF + IVA. Los precios salen de `GET /api/v1/precios`
// (clave `precios_planes` de `configuracion_plataforma`, que el fundador edita en el panel). La API manda con los límites.
// Cambio del fundador del 18-11-2026: se ofrecen Gratis (la prueba), Premium (`pago`) y Corporativo. «1 sucursal» queda en la
// base sin ofrecerse. TODO(definitiva): volver a ofrecer «1 sucursal» si el fundador lo decide.
// TODO(definitiva): leerlos del catálogo `plan` vigente (00 §5.1) a través de la API, en vez de repetirlos aquí.

export type CodigoPlan = "una_sucursal" | "pago" | "corporativo";

export type PlanPublico = {
  codigo: CodigoPlan;
  nombre: string;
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
    codigo: "pago",
    nombre: "Premium",
    resumen: "Para la pyme con varias sucursales y una bodega que las abastece.",
    incluye: [
      "Hasta 16 sucursales, con bodega central y traslados entre ellas",
      "Integración con tu sistema de ventas y stock en la puesta en marcha",
      "Aprobaciones por WhatsApp o Teams",
      "30 usuarios · hasta 50.000 productos",
      "Abastin de forma permanente",
    ],
    accion: { texto: "Prueba 30 días gratis", href: "/registro?plan=pago" },
  },
  {
    codigo: "corporativo",
    nombre: "Corporativo",
    resumen: "Todo Premium, y Abasto carga tus pedidos en los portales B2B de tus proveedores.",
    incluye: [
      "Todo lo de Premium",
      "Carga de pedidos en los portales B2B de tus proveedores",
      "Puesta en marcha acompañada",
    ],
    accion: { texto: "Prueba 30 días gratis", href: "/registro?plan=corporativo" },
  },
];

/** Los precios de un plan, como los guarda `configuracion_plataforma.precios_planes`. */
export type PrecioPlan = {
  /** Nulo: «a conversar» (Corporativo sin precio fijado). */
  mensual_uf: number | null;
  sucursal_adicional_uf: number | null;
  puesta_en_marcha_uf: number;
  puesta_en_marcha_gratis_anual: boolean;
};

export type Precios = { moneda: "UF"; iva_incluido: boolean; planes: Partial<Record<CodigoPlan, PrecioPlan>> };

const uf = (n: number) => `${n.toLocaleString("es-CL", { maximumFractionDigits: 2 })} UF`;

/** «2 UF/mes + IVA» y su detalle («sin instalación», «+ 1 UF por sucursal adicional · …»). Sin precios: el texto anterior. */
export function textoPrecio(precios: Precios | null | undefined, codigo: CodigoPlan): { precio: string; detalle: string } {
  const p = precios?.planes[codigo];
  if (!p) return { precio: "Precio en UF", detalle: "consulta el valor vigente" };
  if (p.mensual_uf === null) return { precio: "A conversar", detalle: "te armamos una propuesta" };
  const iva = precios.iva_incluido ? "" : " + IVA";
  const partes: string[] = [];
  if (p.sucursal_adicional_uf) partes.push(`+ ${uf(p.sucursal_adicional_uf)} por sucursal adicional`);
  if (p.puesta_en_marcha_uf > 0) {
    partes.push(`puesta en marcha ${uf(p.puesta_en_marcha_uf)}${p.puesta_en_marcha_gratis_anual ? " (gratis con contrato anual)" : ""}`);
  } else {
    partes.push("sin instalación");
  }
  return { precio: `${uf(p.mensual_uf)}/mes${iva}`, detalle: partes.join(" · ") };
}

export const NOMBRE_PLAN: Record<string, string> = {
  prueba: "Gratis",
  una_sucursal: "1 sucursal",
  pago: "Premium",
  corporativo: "Corporativo",
  gratis: "Gratis (anterior)",
};

/** El plan que alguien eligió en la portada, si es uno conocido. */
export function planElegido(valor: string | undefined | null): CodigoPlan | null {
  return valor === "una_sucursal" || valor === "pago" || valor === "corporativo" ? valor : null;
}

/** Días que faltan para un término (redondeado hacia arriba; 0 si ya pasó). */
export function diasRestantes(venceEn: string, ahora: Date = new Date()): number {
  return Math.max(0, Math.ceil((new Date(venceEn).getTime() - ahora.getTime()) / 86_400_000));
}

/** Galleta que recuerda, entre el registro y el alta de la empresa, qué plan eligió la persona en la portada. */
export const COOKIE_PLAN_INTERES = "abasto_plan_interes";
