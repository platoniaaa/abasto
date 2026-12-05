import { Plus } from "lucide-react";

import { DienteDeSierra } from "./DienteDeSierra";

/**
 * Cómo calcula Abasto, para quien lleva el abastecimiento. Solo lo que hace el motor (packages/engine/src/abasto_motor),
 * con los nombres de siempre de la gestión de inventarios: nivel objetivo, punto de pedido (solo en las variantes que lo usan),
 * stock de seguridad, nivel de servicio, plazo de entrega y posición de inventario. Cada término con su explicación corta.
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
      "Es el colchón para cuando vendes más de lo normal o el proveedor se atrasa. Cubre la espera hasta tu próximo pedido, el tiempo entre pedidos y el plazo de entrega. En los productos de venta baja usa la distribución de Poisson, donde un promedio simple se equivoca.",
  },
  {
    // servicio.py: TABLA_CSL por frecuencia × valor (0,85 a 0,98 con el ajuste estándar de 0,95); tabla_desde_nivel la mueve y la acota a [0,80; 0,99].
    termino: "Nivel de servicio por segmento",
    explicacion:
      "Es la probabilidad de no quedarte sin stock en cada ciclo de compra. Con el ajuste estándar va de 85 % a 98 % según cuánto se vende cada producto y cuánta plata mueve. Tú eliges cuánto colchón quieres y toda la tabla sube o baja con esa elección.",
  },
  {
    // arbol.py: periódico (R,S) por defecto; (R,s,S) si es importado, plazo >= plazo_largo_min_dias_habiles (60) o el lote mínimo cubre más días que R (Paso 9 y 14); mín-máx por política asignada; cantidades.py: MOQ y múltiplo.
    termino: "Cuándo pedir y hasta dónde llenar",
    explicacion:
      "La regla general es la revisión periódica: cada proveedor tiene sus días de pedido y, en cada uno, Abasto pide lo que falta para llegar al nivel objetivo. Pasa a (s,S), con punto de pedido, si el producto es importado, si el plazo es de 60 días hábiles o más o si el lote mínimo dura más que el tiempo entre pedidos: ahí pide solo cuando la posición baja de ese punto y llena hasta el punto más un lote. Si se lo asignas a un producto, usa mín-máx, que se revisa a diario. Al final redondea al mínimo y al múltiplo de compra del proveedor.",
  },
  {
    // plazo.py: mediana de las OC pasadas, por sucursal y por proveedor; si no hay, el declarado.
    termino: "Plazo de entrega medido",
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
      "Si marcas, o confirmas, los meses fuertes de un producto, Abasto compra antes de ese mes y no sobrecompra cuando termina; si detecta un mes que parece fuerte, te lo pregunta antes de cambiar la cantidad. Los productos nuevos, los que llevan meses sin moverse y los que vendes solo a pedido tienen sus propias reglas, en vez de la fórmula general.",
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
          <figcaption>Esquema con cifras ilustrativas. Abasto calcula el stock de seguridad y el nivel objetivo de cada producto en cada sucursal, con la regla que le toca.</figcaption>
        </figure>

        <div className="pt-reposicion__detalle">
          <div className="pt-cuenta">
            <p className="pt-cuenta__formula">
              <span>Nivel objetivo</span>
              <span>
                <span className="pt-cuenta__signo">=</span> venta esperada hasta que llegue el próximo pedido
              </span>
              <span>
                <span className="pt-cuenta__signo">+</span> stock de seguridad
              </span>
            </p>
            <p className="pt-cuenta__nota">
              En cada día de pedido, Abasto pide lo que falta para llegar a ese nivel, contando lo que ya viene en camino. El stock de seguridad crece con lo
              irregular que es tu venta, con el plazo de entrega y con el nivel de servicio que elijas. Cada cantidad sugerida viene con la regla que la
              produjo y los datos que usó, para que la revises y la discutas con números.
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
