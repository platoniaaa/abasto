/**
 * El «diente de sierra» de la reposición tal como funciona por defecto (revisión periódica (R,S), packages/engine/src/abasto_motor):
 * en cada día de revisión, a intervalos fijos, Abasto arma una orden por lo que falta para llegar al nivel objetivo S, contando
 * lo que ya viene en camino (Q = S − posición); la compra llega después del plazo de entrega del proveedor y el stock sube de golpe.
 *
 * Es un esquema con cifras ilustrativas, pero coherente con la fórmula de la sección: S = d·(E + R + L) + SS, con la espera hasta
 * el pedido E = 0 (se pide el mismo día de la revisión): 4 u/día × (7 + 5) días + 16 u = 64 u. Las cantidades salen de simular esa
 * regla (`simular`), no de dibujarlas a mano: cada orden lleva el stock de ese día más lo pedido igual al nivel objetivo.
 * En la semana de más venta (días 16 a 21) el stock entra en el stock de seguridad sin llegar a cero y la orden siguiente es
 * más grande.
 *
 * Se dibuja dos veces: ancho para pantallas grandes y angosto (menos días) para teléfono y tablet, donde el ancho no dejaría
 * leer los rótulos. El CSS muestra uno y esconde el otro con `display: none`, que también lo saca del árbol de accesibilidad,
 * así que un lector de pantalla oye una sola descripción. Cada dibujo está calculado para que su letra se vea a 11 px o más
 * en el ancho en que se muestra (ver portada.css).
 */

/** Venta normal por día, días entre revisiones (R), plazo de entrega (L) y stock de seguridad, en unidades. */
export const VENTA_DIARIA = 4;
export const DIAS_ENTRE_PEDIDOS = 7;
export const PLAZO_DIAS = 5;
export const STOCK_DE_SEGURIDAD = 16;
/** S = d·(E + R + L) + SS, con E = 0: 4 × (7 + 5) + 16. */
export const NIVEL_OBJETIVO = 64;
/** Primer día de revisión y semana de más venta [desde, hasta) con su venta diaria. */
const PRIMERA_REVISION = 2;
const SEMANA_FUERTE = { desde: 16, hasta: 21, ventaDiaria: 5.2 } as const;
/** Stock en bodega al empezar el dibujo (recién llegada una compra, en régimen). */
const STOCK_INICIAL = 44;
const TOPE = 80;
const DIAS_MAXIMOS = 36;

type Punto = readonly [dia: number, stock: number];
export type Pedido = {
  /** Día de revisión: sale la orden. */
  pide: number;
  llega: number;
  /** Stock en bodega ese día, antes de pedir. */
  stock: number;
  /** Lo que falta para llegar al nivel objetivo, contando lo que ya viene en camino. */
  cantidad: number;
};

const redondea = (n: number) => Math.round(n * 100) / 100;
const ventaEn = (dia: number) => (dia >= SEMANA_FUERTE.desde && dia < SEMANA_FUERTE.hasta ? SEMANA_FUERTE.ventaDiaria : VENTA_DIARIA);

/** Simula la revisión periódica día a día: vértices del stock (cada salto vertical es una compra que llega) y las órdenes. */
export function simular(dias: number): { puntos: Punto[]; pedidos: Pedido[] } {
  const pedidos: Pedido[] = [];
  const puntos: Punto[] = [[0, STOCK_INICIAL]];
  const revisiones: number[] = [];
  for (let d = PRIMERA_REVISION; d <= dias + PLAZO_DIAS; d += DIAS_ENTRE_PEDIDOS) revisiones.push(d);
  const cortes = new Set<number>([SEMANA_FUERTE.desde, SEMANA_FUERTE.hasta]);
  for (const d of revisiones) {
    cortes.add(d);
    cortes.add(d + PLAZO_DIAS);
  }
  const instantes = [...cortes].filter((d) => d > 0 && d <= dias).sort((a, b) => a - b);
  let stock = STOCK_INICIAL;
  let previo = 0;
  for (const t of instantes) {
    // Vende entre el instante anterior y este, con la venta diaria que corresponda a cada tramo de un día.
    for (let d = previo; d < t; d += 1) stock -= ventaEn(d);
    stock = redondea(stock);
    previo = t;
    puntos.push([t, stock]);
    const llegada = pedidos.find((p) => p.llega === t);
    if (llegada) {
      stock = redondea(stock + llegada.cantidad);
      puntos.push([t, stock]);
    }
    if (revisiones.includes(t)) {
      const enCamino = pedidos.filter((p) => p.llega > t).reduce((suma, p) => suma + p.cantidad, 0);
      const cantidad = redondea(NIVEL_OBJETIVO - (stock + enCamino));
      pedidos.push({ pide: t, llega: t + PLAZO_DIAS, stock, cantidad });
    }
  }
  // Cierra en el último día exacto, vendiendo lo que falte.
  if (previo < dias) {
    for (let d = previo; d < dias; d += 1) stock -= ventaEn(d);
    puntos.push([dias, redondea(stock)]);
  }
  return { puntos, pedidos };
}

const SIMULACION = simular(DIAS_MAXIMOS);
/** El punto más bajo: la semana de más venta, que se come parte del stock de seguridad sin llegar a cero. */
export const STOCK_MINIMO = Math.min(...SIMULACION.puntos.map(([, s]) => s));
const BAJO: Punto = SIMULACION.puntos.find(([, s]) => s === STOCK_MINIMO) as Punto;
export const PEDIDOS: readonly Pedido[] = SIMULACION.pedidos;

type Lienzo = {
  id: string;
  ancho: number;
  alto: number;
  dias: number;
  x0: number;
  x1: number;
  arriba: number;
  base: number;
  /** Rótulos de las líneas horizontales, a la derecha del dibujo, en renglones. */
  rotulos: { objetivo: string[]; seguridad: string[] };
  /** La explicación de la orden, sobre la línea del nivel objetivo. */
  revision: string[];
  /** Ancho: la nota va en el dibujo; angosto: va debajo, con el mismo aro. */
  notaBajo: string[];
  notaEnDibujo: boolean;
  plazo: string[];
};

const ANCHO: Lienzo = {
  id: "ancho",
  ancho: 900,
  alto: 376,
  dias: DIAS_MAXIMOS,
  x0: 56,
  x1: 752,
  arriba: 28,
  base: 318,
  rotulos: { objetivo: ["Nivel", "objetivo"], seguridad: ["Stock de", "seguridad"] },
  revision: ["Día de revisión: se pide lo que falta para llegar al nivel objetivo"],
  notaBajo: ["Semana de más", "venta: el stock de", "seguridad evita", "el quiebre"],
  notaEnDibujo: true,
  plazo: ["Plazo de entrega del proveedor"],
};

const ANGOSTO: Lienzo = {
  id: "angosto",
  ancho: 290,
  alto: 392,
  dias: 24,
  x0: 30,
  x1: 204,
  arriba: 44,
  base: 280,
  rotulos: { objetivo: ["Nivel", "objetivo"], seguridad: ["Stock de", "seguridad"] },
  revision: ["Día de revisión: se pide lo", "que falta para llegar al", "nivel objetivo"],
  notaBajo: ["Semana de más venta: el stock de", "seguridad evita el quiebre"],
  notaEnDibujo: false,
  plazo: ["Plazo de entrega del proveedor"],
};

export const DESCRIPCION =
  "El stock de un producto baja día a día con las ventas. En cada día de revisión, que llega a intervalos fijos, Abasto arma la orden " +
  "por lo que falta para llegar al nivel objetivo, contando lo que ya viene en camino, y tú la apruebas con tu «dale». La compra llega " +
  "después del plazo de entrega del proveedor y el stock sube de golpe. En una semana de más venta el stock entra en el stock de " +
  "seguridad, pero no llega a cero: no hay quiebre.";

/** Recorta la serie al largo del lienzo, interpolando el último tramo. */
function serie(puntos: readonly Punto[], dias: number): Punto[] {
  const fuera = puntos.findIndex(([d]) => d > dias);
  if (fuera === -1) return [...puntos];
  const previo = puntos[fuera - 1] as Punto;
  const siguiente = puntos[fuera] as Punto;
  const t = (dias - previo[0]) / (siguiente[0] - previo[0]);
  return [...puntos.slice(0, fuera), [dias, previo[1] + t * (siguiente[1] - previo[1])]];
}

const r = (n: number) => Math.round(n * 10) / 10;

function Renglones({ lineas, x, dy = "1.25em" }: { lineas: string[]; x: number; dy?: string }) {
  return lineas.map((linea, i) => (
    <tspan key={linea} x={x} dy={i === 0 ? 0 : dy}>
      {linea}
    </tspan>
  ));
}

function Grafico({ l }: { l: Lienzo }) {
  const x = (dia: number) => r(l.x0 + (dia * (l.x1 - l.x0)) / l.dias);
  const y = (stock: number) => r(l.base - (stock * (l.base - l.arriba)) / TOPE);
  const trazo = serie(SIMULACION.puntos, l.dias)
    .map(([d, s], i) => `${i === 0 ? "M" : "L"}${x(d)} ${y(s)}`)
    .join(" ");
  const ordenes = PEDIDOS.filter((p) => p.pide <= l.dias);
  const conPlazo = ordenes.filter((p) => p.llega <= l.dias);
  const primero = ordenes[0] as Pedido;
  const fuerte = PEDIDOS.find((p) => p.llega === SEMANA_FUERTE.hasta) as Pedido;
  const yObjetivo = y(NIVEL_OBJETIVO);
  const ySeguridad = y(STOCK_DE_SEGURIDAD);
  const yLlave = l.base + 16;
  const xRotulo = l.x1 + 12;
  const titulo = `pt-sierra-${l.id}-titulo`;
  const desc = `pt-sierra-${l.id}-desc`;
  const verticales = Array.from({ length: Math.floor(l.dias / DIAS_ENTRE_PEDIDOS) }, (_, i) => x((i + 1) * DIAS_ENTRE_PEDIDOS));
  const aro = l.notaEnDibujo ? 9 : 8;
  const yNota = l.base + 70;

  return (
    <svg
      className={`pt-sierra__svg pt-sierra__svg--${l.id}`}
      viewBox={`0 0 ${l.ancho} ${l.alto}`}
      role="img"
      aria-labelledby={titulo}
      aria-describedby={desc}
      xmlns="http://www.w3.org/2000/svg"
    >
      <title id={titulo}>Cómo se repone un producto: el diente de sierra</title>
      <desc id={desc}>{DESCRIPCION}</desc>

      {/* La hoja cuadriculada: una línea por semana y cada 20 unidades. */}
      <g className="pt-sierra__cuadro" aria-hidden="true">
        {verticales.map((vx) => (
          <line key={vx} x1={vx} x2={vx} y1={l.arriba} y2={l.base} />
        ))}
        {[20, 40, 60, 80].map((s) => (
          <line key={s} x1={l.x0} x2={l.x1} y1={y(s)} y2={y(s)} />
        ))}
      </g>

      <rect className="pt-sierra__colchon" x={l.x0} y={ySeguridad} width={l.x1 - l.x0} height={r(l.base - ySeguridad)} />
      <line className="pt-sierra__objetivo" x1={l.x0} x2={l.x1} y1={yObjetivo} y2={yObjetivo} strokeDasharray="7 6" />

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

      {/* Plazo de entrega de cada orden: de que sale a que llega la compra. */}
      {conPlazo.map((p) => (
        <g key={p.pide} className="pt-sierra__plazo">
          <line className="pt-sierra__guia" x1={x(p.pide)} x2={x(p.pide)} y1={y(p.stock)} y2={yLlave} />
          <line className="pt-sierra__guia" x1={x(p.llega)} x2={x(p.llega)} y1={y(STOCK_DE_SEGURIDAD)} y2={yLlave} />
          <path d={`M${x(p.pide)} ${yLlave - 5} V${yLlave} H${x(p.llega)} V${yLlave - 5}`} />
        </g>
      ))}
      <text className="pt-sierra__texto" x={l.notaEnDibujo ? r((x(primero.pide) + x(primero.llega)) / 2) : l.x0} y={yLlave + 22} textAnchor={l.notaEnDibujo ? "middle" : "start"}>
        {l.plazo[0]}
      </text>

      {/* La orden de cada día de revisión: de lo que hay en bodega hasta el nivel objetivo. */}
      {ordenes.map((p) => (
        <g key={p.pide} className="pt-sierra__orden-grupo">
          <line className="pt-sierra__flecha" x1={x(p.pide)} x2={x(p.pide)} y1={y(p.stock)} y2={yObjetivo + 2} />
          <path className="pt-sierra__flecha" d={`M${x(p.pide) - 5} ${yObjetivo + 10} L${x(p.pide)} ${yObjetivo} L${x(p.pide) + 5} ${yObjetivo + 10}`} />
          <circle className="pt-sierra__orden" cx={x(p.pide)} cy={y(p.stock)} r={5.5} />
        </g>
      ))}
      <text className="pt-sierra__texto pt-sierra__texto--fuerte" x={x(primero.pide) + 10} y={yObjetivo - (l.revision.length - 1) * 15 - 9}>
        <Renglones lineas={l.revision} x={x(primero.pide) + 10} dy="15px" />
      </text>
      {l.notaEnDibujo ? (
        <text className="pt-sierra__texto pt-sierra__texto--fuerte" x={x(primero.llega)} y={y(44) - 30} textAnchor="middle">
          <Renglones lineas={["Llega la", "compra"]} x={x(primero.llega)} dy="1.2em" />
        </text>
      ) : null}

      {/* La semana de más venta: el punto más bajo, dentro del stock de seguridad y sin tocar el cero. */}
      <circle className="pt-sierra__bajo" cx={x(BAJO[0])} cy={y(BAJO[1])} r={aro} />
      {l.notaEnDibujo ? (
        <text className="pt-sierra__texto pt-sierra__texto--bajo" x={x(fuerte.pide) + 10} y={y(60)}>
          <Renglones lineas={l.notaBajo} x={x(fuerte.pide) + 10} />
        </text>
      ) : (
        <g>
          <circle className="pt-sierra__bajo" cx={l.x0 + 6} cy={yNota - 4} r={6} />
          <text className="pt-sierra__texto pt-sierra__texto--bajo" x={l.x0 + 20} y={yNota}>
            <Renglones lineas={l.notaBajo} x={l.x0 + 20} />
          </text>
        </g>
      )}

      <text className="pt-sierra__texto pt-sierra__texto--fuerte" x={xRotulo} y={yObjetivo + 5 - 7}>
        <Renglones lineas={l.rotulos.objetivo} x={xRotulo} dy="1.2em" />
      </text>
      <text className="pt-sierra__texto pt-sierra__texto--fuerte" x={xRotulo} y={r((ySeguridad + l.base) / 2) - 4}>
        <Renglones lineas={l.rotulos.seguridad} x={xRotulo} dy="1.2em" />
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
