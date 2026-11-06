import Link from "next/link";

import { llamarApi } from "../../../lib/api";
import { clp, num } from "../../../lib/flujo";
import { IconoSemaforo } from "../IconoSemaforo";
import { type Tablero, TEXTO_SALUD, fecha } from "../tablero";

export default async function Indicadores() {
  const r = await llamarApi<Tablero>("/api/v1/indicadores/tablero");
  if (!r.ok) return <div className="aviso error"><p>{r.error.mensaje}</p></div>;
  const t = r.datos;
  const color = t.salud.color;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Indicadores</h1>
          <p className="sec sin-margen">Datos al {fecha(t.corrida?.fecha_corte ?? null)}</p>
        </div>
      </div>
      <section className="tarjeta mb" aria-labelledby="t-salud">
        <div className="acciones-fila">
          <h2 id="t-salud" className="sin-margen">Salud de tus datos</h2>
          <span className={`chip ${color}`}>
            <IconoSemaforo color={color === "amarillo" ? "ambar" : color} />
            {TEXTO_SALUD[color]}
          </span>
        </div>
        <ul className="lista-limpia">
          <li className="fila-dato"><span>Últimos datos de stock</span><span>{fecha(t.datos.stock_fecha)}</span></li>
          <li className="fila-dato"><span>Últimos datos de ventas</span><span>{fecha(t.datos.ventas_hasta)}</span></li>
          <li className="fila-dato"><span>Días desde la última carga de stock</span><span>{t.salud.dias_sin_stock ?? "—"}</span></li>
          <li className="fila-dato"><span>Productos con stock negativo</span><span>{num(t.salud.fraccion_negativos * 100, 1)}%</span></li>
        </ul>
      </section>
      {!t.semaforo || !t.indicadores ? (
        <p className="tarjeta">Cuando tengas un cálculo, aquí verás tus indicadores. <Link href="/inicio">Ir a Inicio</Link></p>
      ) : (
        <>
          <section className="mb" aria-label="¿Me falta lo importante?">
            <h2>¿Me falta lo importante?</h2>
            <div className="grid g2">
              <article className="tarjeta">
                <h3>Productos en riesgo de quiebre</h3>
                <div className="cifra">{num(t.semaforo.riesgo, 0)}</div>
                <p className="sec sin-margen">{num(t.semaforo.en_cero, 0)} en cero hoy · <Link href="/sugerencias?filtro=riesgo">ver en Sugerencias</Link></p>
              </article>
              <article className="tarjeta">
                <h3>Días de inventario</h3>
                <div className="cifra">{t.indicadores.dias_de_inventario === null ? "—" : `${num(t.indicadores.dias_de_inventario, 1)} días`}</div>
                <details className="ayuda"><summary>¿Cómo se calcula?</summary><p>Tu stock a costo dividido por lo que vendes al día a costo, en la ventana del último cálculo. Son días corridos.</p></details>
              </article>
            </div>
          </section>
          <section className="mb" aria-label="¿Tengo plata dormida?">
            <h2>¿Tengo plata dormida?</h2>
            <div className="grid g2">
              <article className="tarjeta">
                <h3>Exceso</h3>
                <div className="cifra">{clp(t.semaforo.plata_exceso)}</div>
                <p className="sec sin-margen">{num(t.semaforo.sobrestock, 0)} productos con sobrestock</p>
                <details className="ayuda"><summary>¿Cómo se calcula?</summary><p>Lo que tienes más lo que viene por sobre tu nivel objetivo, a costo.</p></details>
              </article>
              <article className="tarjeta">
                <h3>Plata que no se mueve hace más de 6 meses</h3>
                <div className="cifra">{clp(t.indicadores.sin_movimiento_clp)}</div>
                <details className="ayuda"><summary>¿Cómo se calcula?</summary><p>Stock a costo de los productos sin venta en los últimos 180 días, contados desde tus datos más recientes.</p></details>
              </article>
            </div>
          </section>
          <p className="sec">Disponibilidad, venta perdida, costo de mantener y adherencia necesitan más historia: aparecerán cuando el cálculo las entregue.</p>
        </>
      )}
    </>
  );
}
