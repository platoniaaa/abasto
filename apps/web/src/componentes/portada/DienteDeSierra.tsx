/**
 * El «diente de sierra» de la reposición: el stock baja con las ventas, al tocar el punto de pedido sale la orden, durante el
 * tiempo de entrega del proveedor el stock sigue bajando y, cuando llega la compra, sube de golpe. Es un esquema con cifras
 * ilustrativas, pero coherente con la fórmula del motor: punto de pedido = venta en el plazo + stock de seguridad
 * (4,4 u/día × 5 días + 18 u = 40 u). En el segundo ciclo se vende más de lo normal y el stock de seguridad evita el quiebre.
 *
 * Se dibuja dos veces: ancho para pantallas medianas y grandes, y angosto (dos ciclos) para el teléfono, donde el ancho
 * no dejaría leer los rótulos. El CSS muestra uno y esconde el otro con `display: none`, que también lo saca del árbol de
 * accesibilidad, así que un lector de pantalla oye una sola descripción.
 */

/** Unidades en bodega. */
export const PUNTO_DE_PEDIDO = 40;
export const STOCK_DE_SEGURIDAD = 18;
/** Venta normal por día y días que tarda el proveedor: 4,4 × 5 + 18 = 40. */
export const VENTA_DIARIA = 4.4;
export const PLAZO_DIAS = 5;
const TOPE = 80;

type Punto = readonly [dia: number, stock: number];
type Pedido = { pide: number; llega: number };

/** El stock día a día, en vértices: cada salto vertical es una compra que llega. */
const PUNTOS: readonly Punto[] = [
  [0, 78],
  [8.64, 40],
  [13.64, 18],
  [13.64, 70],
  [20.46, 40],
  [25.46, 5],
  [25.46, 57],
  [29.32, 40],
  [34.32, 18],
  [34.32, 70],
  [40, 45],
];
const PEDIDOS: readonly Pedido[] = [
  { pide: 8.64, llega: 13.64 },
  { pide: 20.46, llega: 25.46 },
  { pide: 29.32, llega: 34.32 },
];
/** El punto más bajo: la semana de más venta, que se come parte del stock de seguridad sin llegar a cero. */
const BAJO: Punto = [25.46, 5];

type Lienzo = {
  id: string;
  ancho: number;
  alto: number;
  dias: number;
  x0: number;
  x1: number;
  arriba: number;
  base: number;
  /** Rótulos de las líneas horizontales, a la derecha del dibujo; en el angosto van en dos renglones. */
  rotulos: { pedido: string[]; seguridad: string[]; orden: string[] };
  conNotaBajo: boolean;
};

const ANCHO: Lienzo = {
  id: "ancho",
  ancho: 860,
  alto: 372,
  dias: 40,
  x0: 56,
  x1: 696,
  arriba: 28,
  base: 318,
  rotulos: { pedido: ["Punto de pedido"], seguridad: ["Stock de", "seguridad"], orden: ["Sale la orden"] },
  conNotaBajo: true,
};

const ANGOSTO: Lienzo = {
  id: "angosto",
  ancho: 360,
  alto: 380,
  dias: 27,
  x0: 34,
  x1: 254,
  arriba: 36,
  base: 326,
  rotulos: { pedido: ["Punto de", "pedido"], seguridad: ["Stock de", "seguridad"], orden: ["Sale la", "orden"] },
  conNotaBajo: false,
};

export const DESCRIPCION =
  "El stock de un producto baja día a día con las ventas. Cuando llega al punto de pedido, sale la orden de compra. " +
  "Mientras el proveedor la entrega, el stock sigue bajando hasta acercarse al stock de seguridad, y cuando llega la compra " +
  "sube de golpe. En una semana de más venta el stock entra en el stock de seguridad, pero no llega a cero: no hay quiebre.";

/** Recorta la serie al largo del lienzo, interpolando el último tramo. */
function serie(dias: number): Punto[] {
  const fuera = PUNTOS.findIndex(([d]) => d > dias);
  if (fuera === -1) return [...PUNTOS];
  const previo = PUNTOS[fuera - 1] as Punto;
  const siguiente = PUNTOS[fuera] as Punto;
  const t = (dias - previo[0]) / (siguiente[0] - previo[0]);
  return [...PUNTOS.slice(0, fuera), [dias, previo[1] + t * (siguiente[1] - previo[1])]];
}

const r = (n: number) => Math.round(n * 10) / 10;

function Grafico({ l }: { l: Lienzo }) {
  const x = (dia: number) => r(l.x0 + (dia * (l.x1 - l.x0)) / l.dias);
  const y = (stock: number) => r(l.base - (stock * (l.base - l.arriba)) / TOPE);
  const trazo = serie(l.dias)
    .map(([d, s], i) => `${i === 0 ? "M" : "L"}${x(d)} ${y(s)}`)
    .join(" ");
  const pedidos = PEDIDOS.filter((p) => p.llega <= l.dias);
  const primero = pedidos[0] as Pedido;
  const yPedido = y(PUNTO_DE_PEDIDO);
  const ySeguridad = y(STOCK_DE_SEGURIDAD);
  const yLlave = l.base + 16;
  const xRotulo = l.x1 + 12;
  const titulo = `pt-sierra-${l.id}-titulo`;
  const desc = `pt-sierra-${l.id}-desc`;
  const verticales = Array.from({ length: Math.floor(l.dias / 5) }, (_, i) => x((i + 1) * 5));

  return (
    <svg
      className={`pt-sierra__svg pt-sierra__svg--${l.id}`}
      viewBox={`0 0 ${l.ancho} ${l.alto}`}
      role="img"
      aria-labelledby={`${titulo} ${desc}`}
      xmlns="http://www.w3.org/2000/svg"
    >
      <title id={titulo}>Cómo se repone un producto: el diente de sierra</title>
      <desc id={desc}>{DESCRIPCION}</desc>

      {/* La hoja cuadriculada: una línea cada 5 días y cada 20 unidades. */}
      <g className="pt-sierra__cuadro" aria-hidden="true">
        {verticales.map((vx) => (
          <line key={vx} x1={vx} x2={vx} y1={l.arriba} y2={l.base} />
        ))}
        {[20, 40, 60, 80].map((s) => (
          <line key={s} x1={l.x0} x2={l.x1} y1={y(s)} y2={y(s)} />
        ))}
      </g>

      <rect className="pt-sierra__colchon" x={l.x0} y={ySeguridad} width={l.x1 - l.x0} height={r(l.base - ySeguridad)} />
      <line className="pt-sierra__pedido" x1={l.x0} x2={l.x1} y1={yPedido} y2={yPedido} strokeDasharray="7 6" />

      {/* Ejes: el vertical es el stock en bodega y el horizontal el tiempo. */}
      <line className="pt-sierra__eje" x1={l.x0} x2={l.x0} y1={l.arriba - 8} y2={l.base} />
      <line className="pt-sierra__eje" x1={l.x0} x2={l.x1} y1={l.base} y2={l.base} />
      <text className="pt-sierra__eje-rotulo" x={l.x0 - 14} y={l.arriba - 8} transform={`rotate(-90 ${l.x0 - 14} ${l.arriba - 8})`} textAnchor="end">
        Stock en bodega
      </text>
      <text className="pt-sierra__eje-rotulo" x={xRotulo} y={l.base + 5}>
        Tiempo
      </text>

      <path className="pt-sierra__stock" d={trazo} pathLength={1} />

      {/* Tiempo de entrega de cada orden: de que sale a que llega. Solo la primera lleva el rótulo. */}
      {pedidos.map((p) => (
        <g key={p.pide} className="pt-sierra__plazo">
          <line className="pt-sierra__guia" x1={x(p.pide)} x2={x(p.pide)} y1={yPedido} y2={yLlave} />
          <path d={`M${x(p.pide)} ${yLlave - 5} V${yLlave} H${x(p.llega)} V${yLlave - 5}`} />
        </g>
      ))}
      <text className="pt-sierra__texto" x={r((x(primero.pide) + x(primero.llega)) / 2)} y={yLlave + 22} textAnchor="middle">
        Tiempo de entrega del proveedor
      </text>

      {pedidos.map((p) => (
        <circle key={p.pide} className="pt-sierra__orden" cx={x(p.pide)} cy={yPedido} r={6} />
      ))}
      <text className="pt-sierra__texto pt-sierra__texto--fuerte" x={x(primero.pide) - 10} y={yPedido + 26} textAnchor="end">
        {l.rotulos.orden.map((linea, i) => (
          <tspan key={linea} x={x(primero.pide) - 10} dy={i === 0 ? 0 : "1.2em"}>
            {linea}
          </tspan>
        ))}
      </text>
      <text className="pt-sierra__texto pt-sierra__texto--fuerte" x={x(primero.llega)} y={y(70) - 12} textAnchor="middle">
        Llega la compra
      </text>

      {l.conNotaBajo ? (
        <g>
          <circle className="pt-sierra__bajo" cx={x(BAJO[0])} cy={y(BAJO[1])} r={9} />
          <text className="pt-sierra__texto" x={x(BAJO[0]) + 16} y={y(BAJO[1]) - 24}>
            <tspan x={x(BAJO[0]) + 16}>Semana de más venta:</tspan>
            <tspan x={x(BAJO[0]) + 16} dy="1.25em">
              el stock de seguridad
            </tspan>
            <tspan x={x(BAJO[0]) + 16} dy="1.25em">
              evita el quiebre
            </tspan>
          </text>
        </g>
      ) : (
        <circle className="pt-sierra__bajo" cx={x(BAJO[0])} cy={y(BAJO[1])} r={8} />
      )}

      <text className="pt-sierra__texto pt-sierra__texto--fuerte" x={xRotulo} y={yPedido + 5}>
        {l.rotulos.pedido.map((linea, i) => (
          <tspan key={linea} x={xRotulo} dy={i === 0 ? 0 : "1.2em"}>
            {linea}
          </tspan>
        ))}
      </text>
      <text className="pt-sierra__texto pt-sierra__texto--fuerte" x={xRotulo} y={r((ySeguridad + l.base) / 2) - 4}>
        {l.rotulos.seguridad.map((linea, i) => (
          <tspan key={linea} x={xRotulo} dy={i === 0 ? 0 : "1.2em"}>
            {linea}
          </tspan>
        ))}
      </text>
    </svg>
  );
}

/** El gráfico con sus dos tamaños. */
export function DienteDeSierra() {
  return (
    <div className="pt-sierra">
      <Grafico l={ANCHO} />
      <Grafico l={ANGOSTO} />
    </div>
  );
}
