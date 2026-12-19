// La compra de ejemplo de una ferretería. Cifras sintéticas: ningún cliente, proveedor ni marca real. La muestra la tarjeta del
// registro (`alta/TarjetaEjemplo`).

/** Lo que Abasto calculó para la semana del ejemplo. */
export const COMPRA_EJEMPLO = { monto: "$1.240.000", proveedores: 3 } as const;

export const PEDIR = [
  { producto: "Cemento 25 kg", queda: "Te quedan 8 días", cantidad: 40, unidad: "sacos" },
  { producto: "Pintura látex 1 galón", queda: "Te quedan 5 días", cantidad: 24, unidad: "galones" },
  { producto: "Tornillo 6 mm", queda: "Te quedan 9 días", cantidad: 12, unidad: "cajas" },
  { producto: "Cable 2,5 mm", queda: "Te quedan 6 días", cantidad: 6, unidad: "rollos" },
];

/** El pedido de la portada: el mismo del video. Es una simulación en el navegador, no crea ni envía nada. */
export type ProductoPedido = { nombre: string; unidad: string; unidades: string; precio: number; sugerido: number };

export const PEDIDO: readonly ProductoPedido[] = [
  { nombre: "Látex exterior blanco", unidad: "galón", unidades: "galones", precio: 8900, sugerido: 52 },
  { nombre: "Esmalte al agua", unidad: "unidad", unidades: "unidades", precio: 5200, sugerido: 12 },
  { nombre: "Rodillo antigota", unidad: "unidad", unidades: "unidades", precio: 2650, sugerido: 32 },
  { nombre: "Diluyente sintético", unidad: "unidad", unidades: "unidades", precio: 1750, sugerido: 23 },
];

/** El látex del ejemplo: conviene tener 60, quedan 8 y no viene ninguno en camino. Se venden unos 5,7 por día hábil. */
export const LATEX = { objetivo: 60, quedan: 8, ventaPorDia: 5.69, plazoDias: 4, menos: 40 } as const;

// El espacio de miles va como punto a mano: el servidor y el navegador tienen que escribir lo mismo.
export const pesos = (n: number) => `$${String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".")}`;

export const cantidad = (n: number, p: ProductoPedido) => `${n} ${n === 1 ? p.unidad : p.unidades}`;

export const total = (cantidades: readonly number[]) => PEDIDO.reduce((suma, p, i) => suma + p.precio * (cantidades[i] ?? 0), 0);

export const PREGUNTAS_PEDIDO: readonly { pregunta: string; respuesta: string }[] = [
  {
    pregunta: "¿Por qué 52?",
    respuesta:
      "Para cubrir las ventas previstas y dejar un colchón, conviene tener 60 galones de látex. Te quedan 8 y no viene ninguno en camino. Por eso te propongo pedir 52.",
  },
  {
    pregunta: "¿Por qué hoy?",
    respuesta:
      "Te quedan 8 galones y vendes unos 5,7 por día hábil. Alcanzan para 1,4 días, pero el proveedor tarda 4 días hábiles. Por eso conviene pedir hoy.",
  },
  {
    pregunta: "¿Y si pido menos?",
    respuesta:
      "Con 40 galones en vez de 52, el pedido costaría $106.800 menos. Sumados a los 8 que tienes, quedarías 12 galones por debajo de los 60 que conviene tener.",
  },
];
