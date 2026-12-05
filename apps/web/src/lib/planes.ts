// Los planes que muestra la portada (decisión del fundador del 25-11-2026): Gratis para siempre, con límites suaves, y dos planes de
// pago con precio visible en UF + IVA. Son tres y nada más: nunca se ofrece una prueba de Premium por días. Los precios salen de
// `GET /api/v1/precios` (clave `precios_planes` de `configuracion_plataforma`, que el fundador edita en el panel). La API manda con
// los límites. «1 sucursal» queda en la base sin ofrecerse. TODO(definitiva): volver a ofrecer «1 sucursal» si el fundador lo decide.
// TODO(definitiva): leerlos del catálogo `plan` vigente (00 §5.1) a través de la API, en vez de repetirlos aquí.

export type CodigoPlan = "una_sucursal" | "pago" | "corporativo";

export type PlanPublico = {
  codigo: CodigoPlan;
  nombre: string;
  resumen: string;
  /** Con qué parte: «Todo lo de Gratis, más:». La lista `incluye` dice solo lo que este plan suma al anterior. */
  base: string;
  incluye: string[];
  accion: { texto: string; href: string };
};

/** Gratis para siempre (25-11-2026): sin medio de pago y sin fecha de término. Los límites los fija el plan en la API. */
export const GRATIS = {
  titulo: "Gratis para siempre",
  detalle: "1 sucursal, 2 usuarios, 5.000 productos, 10 proveedores. Sin tarjeta y sin fecha de término.",
  /** Lo que ya trae Gratis, en palabras del dueño. Enviar el pedido al proveedor es de Premium: aquí lo envía la persona. */
  incluye: [
    "Qué comprar, cuánto y cuándo, con el porqué de cada número",
    "El semáforo de tu stock: qué se te acaba y qué te sobra",
    "Abasto arma el pedido de cada proveedor; tú lo apruebas y lo envías",
    "Tus órdenes de compra, desde el borrador hasta que llega el pedido",
  ],
  accion: { texto: "Crear cuenta gratis", href: "/registro" },
} as const;

/** Lo que Premium agrega a Gratis: lo que necesita integraciones o WhatsApp. Lo muestra `/plan`; la portada lo dice punto por
 * punto en `PLANES` y sin nombrar sistemas de venta: esa conexión se coordina en la puesta en marcha y no se promete como lista. */
export const PREMIUM_AGREGA =
  "Abasto envía tus pedidos al proveedor y te pide la aprobación por WhatsApp, avisos por correo y WhatsApp, archivo listo para cargar en portales B2B, conexión con tu sistema de ventas, coordinada en la puesta en marcha, sin tope de proveedores, cargas ni historial, y muchas más conversaciones con Abasto.";

/** El botón con que la persona aprueba una propuesta de Abasto: en Gratis solo aprueba (la persona envía la orden después). */
export function textoBotonAprobar(enviaAlProveedor: boolean): string {
  return enviaAlProveedor ? "Dale, aprobar y enviar" : "Dale, aprobar";
}

export const PLANES: readonly PlanPublico[] = [
  {
    codigo: "pago",
    nombre: "Premium",
    resumen: "Para dejar de perseguir pedidos: tú das el «dale» y Abasto se encarga del resto.",
    base: "Todo lo de Gratis, más:",
    incluye: [
      "Abasto envía tus pedidos al proveedor: te ahorras los correos y las llamadas",
      "Si a tu proveedor le compras por su portal B2B, te deja el archivo listo para cargar",
      "Apruebas desde WhatsApp o Teams, sin entrar a la app",
      "Te enteras a tiempo, con avisos por correo y WhatsApp",
      "Todas tus sucursales en un lugar: hasta 16 sucursales, con bodega central y traslados entre ellas",
      "Todo tu equipo adentro: 30 usuarios y hasta 50.000 productos",
      "Sin topes de proveedores, cargas ni historial, y muchas más conversaciones con Abasto",
      "Conexión con tu sistema de ventas y stock, coordinada en la puesta en marcha",
    ],
    accion: { texto: "Contratar", href: "/registro?plan=pago" },
  },
  {
    codigo: "corporativo",
    nombre: "Corporativo",
    resumen: "Para que Abasto cargue tus pedidos en el portal de cada proveedor.",
    base: "Todo lo de Premium, más:",
    incluye: [
      "Carga en portales B2B: Abasto carga el pedido en el portal de tu proveedor y tú revisas y das el «enviar» final; la coordinamos contigo, portal por portal",
      "Puesta en marcha acompañada: dejamos todo andando contigo",
    ],
    accion: { texto: "Hablemos", href: "/registro?plan=corporativo" },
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

/** «2 UF/mes + IVA» y cada parte de su detalle por separado («+ 1 UF por sucursal adicional», «sin instalación»…). La portada
 * pone cada parte en su línea. Sin precios: el texto anterior. */
export function partesPrecio(precios: Precios | null | undefined, codigo: CodigoPlan): { precio: string; partes: string[] } {
  const p = precios?.planes[codigo];
  if (!p) return { precio: "Precio en UF", partes: ["consulta el valor vigente"] };
  if (p.mensual_uf === null) return { precio: "A conversar", partes: ["te armamos una propuesta"] };
  const iva = precios.iva_incluido ? "" : " + IVA";
  const partes: string[] = [];
  if (p.sucursal_adicional_uf) partes.push(`+ ${uf(p.sucursal_adicional_uf)} por sucursal adicional`);
  if (p.puesta_en_marcha_uf > 0) {
    partes.push(`puesta en marcha ${uf(p.puesta_en_marcha_uf)}${p.puesta_en_marcha_gratis_anual ? " (gratis con contrato anual)" : ""}`);
  } else {
    partes.push("sin instalación");
  }
  return { precio: `${uf(p.mensual_uf)}/mes${iva}`, partes };
}

/** El precio con su detalle en una sola línea («+ 1 UF por sucursal adicional · …»), como lo muestra `/plan`. */
export function textoPrecio(precios: Precios | null | undefined, codigo: CodigoPlan): { precio: string; detalle: string } {
  const { precio, partes } = partesPrecio(precios, codigo);
  return { precio, detalle: partes.join(" · ") };
}

export const NOMBRE_PLAN: Record<string, string> = {
  gratis: "Gratis",
  prueba: "Gratis",
  una_sucursal: "1 sucursal",
  pago: "Premium",
  corporativo: "Corporativo",
};

/** El plan que alguien eligió en la portada, si es uno conocido. */
export function planElegido(valor: string | undefined | null): CodigoPlan | null {
  return valor === "una_sucursal" || valor === "pago" || valor === "corporativo" ? valor : null;
}


/** Galleta que recuerda, entre el registro y el alta de la empresa, qué plan eligió la persona en la portada. */
export const COOKIE_PLAN_INTERES = "abasto_plan_interes";
