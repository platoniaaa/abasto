import { Plus } from "lucide-react";

import { DienteDeSierra } from "./DienteDeSierra";

/**
 * Cómo calcula Abasto, para quien lleva el abastecimiento. Solo lo que hace el motor (packages/engine/src/abasto_motor),
 * con los nombres de siempre de la gestión de inventarios: punto de pedido, stock de seguridad, nivel de servicio, tiempo de
 * entrega y posición de inventario. Cada término con su explicación corta.
 */
export const MODELO: { termino: string; explicacion: string }[] = [
  {
    // arbol.py: IP = máx(0, F) − comprometido + tránsito.
    termino: "Posición de inventario",
    explicacion:
      "Abasto no mira solo lo que hay en bodega: suma lo que ya viene en camino y resta lo comprometido con clientes. Así no vuelve a pedir lo que ya pediste.",
  },
  {
    // servicio.py: SS = k × σ_PI con PI = espera + revisión + plazo; Poisson con λ < 10.
    termino: "Stock de seguridad",
    explicacion:
      "Es el colchón para cuando vendes más de lo normal o el proveedor se atrasa. Cubre el tiempo de entrega más el tiempo hasta la próxima revisión. En los productos de venta baja usa la distribución de Poisson, donde un promedio simple se equivoca.",
  },
  {
    // servicio.py: TABLA_CSL por frecuencia × valor (0,85 a 0,98) y CSL_CRITICO = 0,98.
    termino: "Nivel de servicio por segmento",
    explicacion:
      "Es la probabilidad de no quedarte sin stock en cada ciclo de compra. Va de 85 % a 98 % según cuánto se vende cada producto y cuánta plata mueve, y los productos críticos tienen el más alto.",
  },
  {
    // arbol.py, modos: periódico (R,S), (R,s,S) con lote mínimo o importado, mín-máx por política asignada; cantidades.py: MOQ y múltiplo.
    termino: "Cuándo pedir y hasta dónde llenar",
    explicacion:
      "La regla general es la revisión periódica: cada proveedor tiene su frecuencia de pedido y Abasto repone hasta un nivel objetivo. Si el proveedor exige un lote mínimo grande o es importado, usa (s,S): pide solo al bajar del punto de pedido. También usa mín-máx si se lo asignas a un producto. Al final redondea al mínimo y al múltiplo de compra del proveedor.",
  },
  {
    // plazo.py: mediana de las OC pasadas, por sucursal y por proveedor; si no hay, el declarado.
    termino: "Tiempo de entrega medido",
    explicacion:
      "Lo que de verdad tarda cada proveedor, medido con tus órdenes pasadas, por proveedor y por sucursal. Si todavía no hay historia, usa el plazo que declaraste.",
  },
  {
    // demanda.py: reconstrucción de días censurados y winsorización.
    termino: "Demanda depurada",
    explicacion:
      "Antes de calcular, Abasto limpia tu historia: recorta los meses fuera de lo normal para que una venta rara no infle la compra y, con tu stock diario, corrige los días sin producto, porque ahí vendiste poco por falta de stock y no de clientes.",
  },
  {
    // clasificacion.py: frecuencia F-A a F-D, valor V-A a V-C y patrón.
    termino: "Clasificación ABC y patrón de venta",
    explicacion:
      "Ordena tus productos por cuánta plata mueven (A, B o C), por cuántos meses se venden y por su patrón: regular (se vende parejo), errático (seguido, pero en cantidades muy distintas), esporádico (de vez en cuando) o grumoso (pocas veces y en cantidades muy distintas).",
  },
  {
    // temporada_alta.py y arbol.py, Pasos 1 a 6.
    termino: "Temporadas y casos especiales",
    explicacion:
      "Si un producto vende más en ciertos meses, Abasto compra antes del mes fuerte y no sobrecompra cuando la temporada termina. Los productos nuevos, los que llevan meses sin moverse y los que vendes solo a pedido tienen sus propias reglas, en vez de la fórmula general.",
  },
];

const ICONO = { strokeWidth: 1.75, "aria-hidden": true } as const;

export function SeccionModelo() {
  return (
    <section className="pt-seccion pt-reposicion" aria-labelledby="modelo">
      <div className="pt-ancho">
        <div className="pt-reposicion__cabeza">
          <h2 id="modelo" className="pt-titulo pt-reposicion__titulo">
            Las cantidades salen de un modelo de reposición, no de una IA
          </h2>
          <p className="pt-intro">
            Para quien lleva el abastecimiento: Abasto usa los métodos clásicos de gestión de inventarios con tus ventas, tu stock y lo que de verdad tarda cada
            proveedor. La IA conversa contigo y te explica los números, pero no los calcula ni los cambia.
          </p>
        </div>

        <figure className="pt-reposicion__figura">
          <DienteDeSierra />
          <figcaption>Esquema con cifras ilustrativas. Abasto calcula estas líneas para cada producto en cada sucursal.</figcaption>
        </figure>

        <div className="pt-reposicion__detalle">
          <div className="pt-cuenta">
            <p className="pt-cuenta__formula">
              <span>Punto de pedido</span>
              <span>
                <span className="pt-cuenta__signo">=</span> venta esperada durante el tiempo de entrega
              </span>
              <span>
                <span className="pt-cuenta__signo">+</span> stock de seguridad
              </span>
            </p>
            <p className="pt-cuenta__nota">
              El stock de seguridad crece con lo irregular que es tu venta, con lo que tarda el proveedor y con el nivel de servicio de cada producto. Cada
              cantidad sugerida viene con la regla que la produjo y los datos que usó, para que la revises y la discutas con números.
            </p>
          </div>
          <div className="pt-modelo__lista">
            {MODELO.map((m) => (
              <details key={m.termino} name="pt-modelo" className="pt-modelo__punto">
                <summary>
                  {m.termino}
                  <Plus size={20} {...ICONO} />
                </summary>
                <p>{m.explicacion}</p>
              </details>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
