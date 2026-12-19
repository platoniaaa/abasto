// La ficha del proveedor (confianza T3): tipos de la API y funciones puras para armar el cuerpo del PATCH y los textos. Todo número
// (frecuencia, costos, ahorro) viene de la API, que lo saca del motor: aquí solo se le da formato.
import type { CanalPedido } from "../abastin/tipos";

// Iguales a los de `lib/flujo` (que es solo del servidor): la tarjeta de Abasto también los usa en el navegador.
const clp = (n: number) => `$${Math.round(n).toLocaleString("es-CL")}`;
const num = (n: number, decimales = 2) => n.toLocaleString("es-CL", { maximumFractionDigits: decimales });

export type Faltante = { campo: string; importancia: "necesario" | "util"; texto: string };

export type Frecuencia = {
  estado: "ok" | "falta_costo_pedir" | "sin_compras" | "sin_actual";
  revision_optima_dias_habiles: number | null;
  revision_libro_dias_habiles: number | null;
  revision_actual_dias_habiles: number | null;
  pedidos_al_anio_optimo: number | null;
  costo_anual_actual_clp: number | null;
  costo_anual_optimo_clp: number | null;
  ahorro_anual_clp: number | null;
  valor_anual_clp: number;
  costo_pedir_clp: number | null;
  ciclo_minimo_dias_habiles: number | null;
  formula: string;
  formula_con_numeros: string;
  vida_util_limita: boolean;
  provisional: boolean;
  aviso: string;
};

export type ProductoDeProveedor = {
  producto_id: string;
  revision: number;
  codigo: string;
  nombre: string;
  moq: number | null;
  multiplo: number | null;
  es_principal: boolean;
};

export type Ficha = {
  id: string;
  revision: number;
  codigo: string;
  nombre: string;
  rut?: string | null;
  contacto_nombre: string | null;
  contacto_telefono: string | null;
  correo_pedidos: string | null;
  canal_pedido: CanalPedido;
  whatsapp_pedidos: string | null;
  portal_url: string | null;
  portal_disponible: boolean;
  plazo_declarado_dias_corridos: number;
  dias_pedido: number[] | null;
  dias_despacho: number[] | null;
  cada_dias_habiles: number | null;
  monto_minimo_clp: number;
  moq_defecto: number;
  multiplo_defecto: number;
  forma_envio: "despacho" | "retiro" | null;
  costo_pedir_clp: number | null;
  es_importado: boolean;
  faltantes: Faltante[];
  completo_pct: number;
  en_plan: boolean;
  aviso_plan: string | null;
  frecuencia: Frecuencia | null;
  productos: ProductoDeProveedor[];
  ayuda_costo_pedir: string;
  aviso: string | null;
};

export const DIAS: [number, string][] = [
  [1, "Lun"],
  [2, "Mar"],
  [3, "Mié"],
  [4, "Jue"],
  [5, "Vie"],
  [6, "Sáb"],
  [7, "Dom"],
];

/** «Faltan 3 datos» o «Completo», como en la lista. */
export function textoFaltantes(n: number): string {
  if (n === 0) return "Completo";
  return n === 1 ? "Falta 1 dato" : `Faltan ${n} datos`;
}

export function textoDias(dias: number[] | null): string {
  if (!dias || dias.length === 0) return "Sin definir";
  return dias.map((d) => DIAS.find(([n]) => n === d)?.[1] ?? String(d)).join(", ");
}

/** El bloque «Cada cuánto conviene pedir» en palabras. `null` si no hay qué decir (sin compras en el cálculo). */
const PROVISIONAL = " (es provisional: sale de pocos meses de ventas)";
const FALTA_COSTO_PEDIR = "Pon tu costo de pedir y te digo cada cuánto conviene pedir.";

export function textoFrecuencia(fr: Frecuencia | null, costoPedir: number | null = null): string | null {
  // Sin corrida del motor no hay frecuencia, pero si falta el costo de pedir igual se pide (empresa nueva).
  if (fr === null) return costoPedir === null ? FALTA_COSTO_PEDIR : null;
  if (fr.estado === "sin_compras") return null;
  if (fr.estado === "falta_costo_pedir" || fr.revision_optima_dias_habiles === null) return FALTA_COSTO_PEDIR;
  const optimo = num(fr.revision_optima_dias_habiles, 1);
  const k = clp(fr.costo_pedir_clp ?? 0);
  if (fr.revision_actual_dias_habiles === null || fr.ahorro_anual_clp === null) {
    return `Con un costo de pedir de ${k}, conviene pedir cada ${optimo} días hábiles${fr.provisional ? PROVISIONAL : ""}.`;
  }
  const actual = num(fr.revision_actual_dias_habiles, 1);
  if (fr.ahorro_anual_clp <= 0) return `Hoy pides cada ${actual} días hábiles. Con un costo de pedir de ${k}, ya estás pidiendo cada cuánto conviene.`;
  const ahorro = `Ahorrarías unos ${clp(fr.ahorro_anual_clp)} al año${fr.provisional ? PROVISIONAL : ""}.`;
  return `Hoy pides cada ${actual} días hábiles. Con un costo de pedir de ${k}, conviene cada ${optimo}. ${ahorro}`;
}

/** El aviso cuando, por los días en que toma pedidos, no se alcanza a pedir antes de la mitad de la vida útil. */
export const TEXTO_VIDA_UTIL =
  "Ojo: con los días en que le pides, no alcanzas a pedir antes de la mitad de la vida útil de sus productos que vencen. Pide justo lo necesario.";

const ENTEROS = ["plazo_declarado_dias_corridos"] as const;
const NUMEROS_OBLIGATORIOS = ["monto_minimo_clp", "moq_defecto", "multiplo_defecto"] as const;
const NUMEROS_OPCIONALES = ["costo_pedir_clp", "cada_dias_habiles"] as const;
const TEXTOS = ["nombre", "rut", "contacto_nombre", "contacto_telefono", "correo_pedidos", "whatsapp_pedidos", "portal_url"] as const;

/** Los miles como se escriben en Chile: «1.000», «12.500», «1.000.000», con decimales tras la coma («1.000,5»). */
const MILES_A_LA_CHILENA = /^-?[1-9]\d{0,2}(\.\d{3})+(,\d+)?$/;

/** «12.500» o «12500» o «2,5»: punto de miles y coma decimal, como se escribe en Chile. El punto es de miles solo si el texto
 * calza con los miles a la chilena; si no, un punto solo es decimal, como lo escribe quien usa punto decimal: «0.125» es 0,125
 * (no 125) y «0.500» es 0,5. Lo que no se lee así («1.000.5», «abc») da NaN. */
export function numero(texto: string): number {
  const limpio = texto.replace(/\$/g, "").replace(/\s/g, "");
  return Number((MILES_A_LA_CHILENA.test(limpio) ? limpio.replace(/\./g, "") : limpio).replace(",", "."));
}

/** Un número de la API escrito en un campo para editarlo, como lo vuelve a leer `numero()`: coma decimal y sin punto de miles
 * («1260,504»). Con `String(n)` saldría, por ejemplo, «100.125», que `numero()` lee como 100.125 (cien mil ciento veinticinco):
 * guardar sin tocarlo lo multiplicaría por 1.000. Hasta 4 decimales, los de `abasto.cantidad` y `abasto.monto_clp`. */
export function numeroParaCampo(n: number | null | undefined): string {
  return n === null || n === undefined ? "" : n.toLocaleString("es-CL", { useGrouping: false, maximumFractionDigits: 4 });
}

/** El cuerpo del PATCH desde el formulario de la ficha. Un texto vacío borra el dato; un número obligatorio vacío no se manda. */
export function cuerpoDeFicha(datos: FormData): Record<string, unknown> {
  const cuerpo: Record<string, unknown> = {};
  const valor = (campo: string) => (datos.has(campo) ? String(datos.get(campo) ?? "").trim() : null);
  for (const campo of TEXTOS) {
    const v = valor(campo);
    if (v !== null) cuerpo[campo] = v === "" ? null : v;
  }
  for (const campo of [...ENTEROS, ...NUMEROS_OBLIGATORIOS]) {
    const v = valor(campo);
    if (v) cuerpo[campo] = numero(v);
  }
  for (const campo of NUMEROS_OPCIONALES) {
    const v = valor(campo);
    if (v !== null) cuerpo[campo] = v === "" ? null : numero(v);
  }
  if (datos.has("canal_pedido")) cuerpo.canal_pedido = String(datos.get("canal_pedido"));
  if (datos.has("forma_envio")) cuerpo.forma_envio = String(datos.get("forma_envio")) || null;
  if (datos.has("es_importado_presente")) cuerpo.es_importado = datos.get("es_importado") === "on";
  for (const campo of ["dias_pedido", "dias_despacho"]) {
    if (datos.has(`${campo}_presente`)) {
      const dias = datos.getAll(campo).map((d) => Number(d));
      cuerpo[campo] = dias.length > 0 ? dias : null;
    }
  }
  return cuerpo;
}

/** Cómo se lee cada campo en la tarjeta «Esto voy a guardar». */
export const ETIQUETA_CAMPO: Record<string, string> = {
  nombre: "Nombre",
  rut: "RUT",
  plazo_declarado_dias_corridos: "Plazo de entrega",
  dias_pedido: "Días en que le pides",
  dias_despacho: "Días en que despacha",
  cada_dias_habiles: "Cada cuántos días hábiles le pides",
  monto_minimo_clp: "Monto mínimo",
  costo_pedir_clp: "Costo de pedir",
  forma_envio: "Forma de envío",
  contacto_nombre: "Contacto",
  contacto_telefono: "Teléfono",
  correo_pedidos: "Correo de pedidos",
  canal_pedido: "Canal de pedido",
  whatsapp_pedidos: "WhatsApp de pedidos",
  portal_url: "Portal",
  moq_defecto: "Mínimo por producto",
  multiplo_defecto: "Múltiplo",
  es_importado: "Importado",
};

/** El valor de un campo de la propuesta en palabras: «7 días corridos», «$12.000», «Lun, Jue». */
export function valorLegible(campo: string, valor: unknown): string {
  if (valor === null || valor === undefined || valor === "") return "Sin dato";
  if (campo === "dias_pedido" || campo === "dias_despacho") return textoDias(valor as number[]);
  if (campo === "plazo_declarado_dias_corridos") return `${num(Number(valor), 0)} días corridos`;
  if (campo === "cada_dias_habiles") return `${num(Number(valor), 1)} días hábiles`;
  if (campo === "monto_minimo_clp" && Number(valor) === 0) return "Sin monto mínimo";
  if (campo === "monto_minimo_clp" || campo === "costo_pedir_clp") return clp(Number(valor));
  if (campo === "forma_envio") return valor === "retiro" ? "Lo vas a buscar" : "Te lo despachan";
  if (typeof valor === "boolean") return valor ? "Sí" : "No";
  return String(valor);
}
