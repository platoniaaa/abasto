// El catálogo de preguntas del arranque (05 §3.2, OB01 a OB15). Las de proveedores (OB10 a OB13) se responden por proveedor en su
// ficha, con la ayuda de Abastín, que guarda solo lo que la persona confirma (confianza T3, 25-11-2026; RF-ABA-010.CA4).
// Desde el rediseño del alta (28-11-2026) nada de esto se pregunta al registrarse: el alta pide el rubro y dónde registra sus ventas
// (OB01 y OB05), la bienvenida hace una sola pregunta (OB15, abajo) y el resto se responde cuando la persona quiera, en
// Configuración, «Afinar las sugerencias».
export type Campo = { nombre: string; etiqueta: string; tipo: "texto" | "numero" | "opciones"; opciones?: [string, string][]; opcional?: boolean };
export type Pregunta = {
  codigo: string;
  /** El nombre corto de la pregunta, para la lista de «Afinar las sugerencias». */
  titulo: string;
  texto: string;
  campos: Campo[];
  siNoResponde: string;
  /** Se responde por proveedor en su ficha (OB10 a OB13): el arranque lleva a Proveedores en vez de preguntarla una vez. */
  porProveedor?: boolean;
};

export const PASO_PROVEEDORES =
  "Ahora tus proveedores. Cada uno tiene su plazo, sus días de pedido, su monto mínimo y lo que te cuesta pedirle. Los completamos uno por uno en su ficha: yo te pregunto y tú confirmas antes de que guarde.";

const SI_NO: [string, string][] = [["si", "Sí"], ["no", "No"]];
const SI_NO_NOSE: [string, string][] = [["si", "Sí"], ["no", "No"], ["no_se", "No sé"]];

export const PREGUNTAS: Pregunta[] = [
  {
    codigo: "OB01",
    titulo: "Nombre, RUT y rubro",
    texto: "Para partir, ¿cuál es el RUT de tu empresa y a qué se dedica? El nombre ya lo tengo; corrígelo si hace falta.",
    siNoResponde: "Queda el nombre con que te registraste.",
    campos: [
      { nombre: "nombre_fantasia", etiqueta: "Nombre", tipo: "texto" },
      { nombre: "rut", etiqueta: "RUT (por ejemplo 76.123.456-0)", tipo: "texto", opcional: true },
      { nombre: "rubro", etiqueta: "Rubro", tipo: "opciones", opciones: [["distribuidora", "Distribuidora"], ["ferreteria", "Ferretería"], ["repuestos", "Repuestos"], ["otro", "Otro"]] },
    ],
  },
  {
    codigo: "OB02",
    titulo: "Lo que más te duele",
    texto: "¿Qué te duele más hoy: perder ventas porque te falta stock, tener plata parada en bodega o el tiempo que te toma armar los pedidos?",
    siNoResponde: "Tu Inicio queda en el orden normal.",
    campos: [{ nombre: "dolor_principal", etiqueta: "Lo que más te duele", tipo: "opciones", opciones: [["quiebres", "Perder ventas por falta de stock"], ["sobrestock", "Plata parada en bodega"], ["tiempo_pedidos", "El tiempo de armar pedidos"]] }],
  },
  {
    codigo: "OB03",
    titulo: "Sucursales y bodegas",
    texto: "¿Cuántas sucursales y bodegas tienes? ¿Hay una bodega central? ¿Esa bodega también vende directo?",
    siNoResponde: "Sigues con tu sucursal principal.",
    campos: [
      { nombre: "sucursales_total", etiqueta: "Sucursales y bodegas", tipo: "numero" },
      { nombre: "tiene_bodega_central", etiqueta: "¿Hay bodega central?", tipo: "opciones", opciones: SI_NO },
      { nombre: "bodega_vende", etiqueta: "¿La bodega vende directo?", tipo: "opciones", opciones: SI_NO },
    ],
  },
  {
    codigo: "OB04",
    titulo: "Días de atención",
    texto: "¿Qué días abre tu local? ¿Tuviste cierres largos en los últimos 24 meses, como inventarios o mudanzas?",
    siNoResponde: "Uso lunes a viernes.",
    campos: [
      { nombre: "dias_atencion", etiqueta: "Días de atención", tipo: "opciones", opciones: [["lunes_viernes", "Lunes a viernes"], ["lunes_sabado", "Lunes a sábado"], ["todos", "Todos los días"]] },
      { nombre: "cierres", etiqueta: "Cierres largos (opcional)", tipo: "texto", opcional: true },
    ],
  },
  {
    codigo: "OB05",
    titulo: "Dónde registras tus ventas",
    texto: "¿Con qué sistema vendes y llevas el stock?",
    siNoResponde: "Lo dejamos sin definir.",
    campos: [{ nombre: "sistema_ventas", etiqueta: "Sistema", tipo: "opciones", opciones: [["bsale", "Bsale"], ["defontana", "Defontana"], ["nubox", "Nubox"], ["laudus", "Laudus"], ["softland", "Softland"], ["random", "Random"], ["manager", "Manager"], ["odoo", "Odoo"], ["otro", "Otro"], ["solo_excel", "Solo Excel"]] }],
  },
  {
    codigo: "OB06",
    titulo: "Cuánta historia de ventas tienes",
    texto: "¿Cuántos meses de ventas puedes sacar de tu sistema, por documento o por producto y mes? Súbeme 12 meses de ventas, ideal 24. Con menos igual te ayudo, pero te aviso qué números son provisionales.",
    siNoResponde: "Uso lo que subas.",
    campos: [
      { nombre: "meses_ventas_disponibles", etiqueta: "Meses disponibles", tipo: "numero" },
      { nombre: "nivel_detalle", etiqueta: "Detalle", tipo: "opciones", opciones: [["documento", "Por documento"], ["producto_mes", "Por producto y mes"]] },
    ],
  },
  {
    codigo: "OB07",
    titulo: "Costo y precio en tu archivo",
    texto: "Tu archivo, ¿trae el costo unitario y el precio de venta? ¿El costo viene con o sin IVA?",
    siNoResponde: "Tomo el costo como sin IVA.",
    campos: [
      { nombre: "trae_costo", etiqueta: "¿Trae costo?", tipo: "opciones", opciones: SI_NO },
      { nombre: "trae_precio", etiqueta: "¿Trae precio de venta?", tipo: "opciones", opciones: SI_NO },
      { nombre: "costo_con_iva", etiqueta: "¿El costo incluye IVA?", tipo: "opciones", opciones: SI_NO_NOSE },
    ],
  },
  {
    codigo: "OB08",
    titulo: "Qué stock vas a subir",
    texto: "El stock que vas a subir, ¿es el físico, lo que hay en la bodega, o el disponible, ya descontado lo vendido que falta retirar?",
    siNoResponde: "Lo tomo como físico.",
    campos: [{ nombre: "tipo_stock", etiqueta: "Tipo de stock", tipo: "opciones", opciones: [["fisico", "Físico"], ["disponible", "Disponible"], ["no_se", "No sé"]] }],
  },
  {
    codigo: "OB09",
    titulo: "Tus proveedores principales",
    texto: "¿Cuáles son los 5 a 10 proveedores que concentran tus compras?",
    siNoResponde: "Todos usan los valores de la planilla.",
    campos: [{ nombre: "proveedores", etiqueta: "Nombres, separados por coma", tipo: "texto" }],
  },
  {
    codigo: "OB10",
    titulo: "Cada cuánto les pides",
    porProveedor: true,
    texto: "Con tus proveedores principales: ¿cada cuánto les pides?",
    siNoResponde: "Reviso todos los días.",
    campos: [{ nombre: "frecuencia", etiqueta: "Frecuencia", tipo: "opciones", opciones: [["cualquier_dia", "Cualquier día"], ["semanal", "Una vez a la semana"], ["quincenal", "Cada dos semanas"], ["mensual", "Una vez al mes"]] }],
  },
  {
    codigo: "OB11",
    titulo: "Cuánto se demoran en llegar",
    porProveedor: true,
    texto: "Desde que envías la orden, ¿cuántos días se demoran de verdad en llegar? ¿Es confiable o varía mucho?",
    siNoResponde: "Uso el plazo de tu planilla de proveedores.",
    campos: [
      { nombre: "plazo_dias", etiqueta: "Días", tipo: "numero" },
      { nombre: "variabilidad", etiqueta: "¿Qué tan confiable?", tipo: "opciones", opciones: [["baja", "Confiable"], ["media", "Varía un poco"], ["alta", "Varía mucho"]] },
    ],
  },
  {
    codigo: "OB12",
    titulo: "Monto mínimo por pedido",
    porProveedor: true,
    texto: "¿Te exigen un monto mínimo por pedido, o te dan flete gratis sobre cierto monto?",
    siNoResponde: "Sin monto mínimo.",
    campos: [{ nombre: "monto_minimo_clp", etiqueta: "Monto mínimo en pesos", tipo: "numero" }],
  },
  {
    codigo: "OB13",
    titulo: "Venta por caja o pallet",
    porProveedor: true,
    texto: "¿Venden solo por caja, display o pallet, o con un mínimo por producto?",
    siNoResponde: "Uso el mínimo y el múltiplo de tu planilla.",
    campos: [{ nombre: "vende_por_empaque", etiqueta: "¿Venden por empaque?", tipo: "opciones", opciones: SI_NO }],
  },
  {
    codigo: "OB14",
    titulo: "Qué hace tu cliente si falta algo",
    texto: "Cuando te falta un producto, ¿qué hace normalmente tu cliente?",
    siNoResponde: "Lo dejamos sin definir.",
    campos: [{ nombre: "reaccion_cliente", etiqueta: "Lo más común", tipo: "opciones", opciones: [["espera", "Deja el pedido y espera"], ["sustituto", "Se lleva otro parecido"], ["se_va", "Se va a la competencia"]] }],
  },
  {
    codigo: "OB15",
    titulo: "Cuánto aceptas quedarte sin stock",
    texto: "¿Qué tanto aceptas quedarte sin un producto? Mientras menos, más stock vas a tener en bodega.",
    siNoResponde: "Parto con «Pocas veces (95%)»: un punto medio entre que te falte y tener plata parada.",
    campos: [{ nombre: "nivel_servicio", etiqueta: "Lo que prefieres", tipo: "opciones", opciones: [["0.98", "Casi nunca (98%)"], ["0.95", "Pocas veces (95%)"], ["0.9", "Prefiero tener menos stock (90%)"]] }],
  },
];

/** La única pregunta de la bienvenida, en palabras del dueño: cambia el cálculo (el nivel de servicio de OB15). */
export const PREGUNTA_BIENVENIDA = "¿Qué te duele más: quedarte sin stock o tener plata parada?";

/**
 * Las respuestas de la bienvenida. Cada una se traduce a los valores que ya acepta el arranque: el nivel de servicio de OB15 y lo
 * que más le duele de OB02 (es la misma pregunta: no se le hace dos veces). «No lo sé todavía» no guarda nada y rige el valor por
 * defecto de OB15 (95%).
 */
export const RESPUESTAS_BIENVENIDA = [
  { valor: "quiebres", texto: "Quedarme sin stock", detalle: "Te sugiero comprar con un colchón, para que casi nunca te falte.", nivel: "0.98" },
  { valor: "sobrestock", texto: "Tener plata parada", detalle: "Te sugiero comprar más justo, aunque alguna vez te falte algo.", nivel: "0.9" },
  { valor: "no_se", texto: "No lo sé todavía", detalle: "Parto con un punto medio y lo cambias cuando quieras.", nivel: null },
] as const;

export type RespuestaBienvenida = (typeof RESPUESTAS_BIENVENIDA)[number]["valor"];

/** Las preguntas que se afinan en Configuración: todas menos OB01, que ya está en «Datos de la empresa». */
export const PREGUNTAS_PARA_AFINAR = PREGUNTAS.filter((p) => p.codigo !== "OB01");
