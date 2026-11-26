import Link from "next/link";

import { llamarApi } from "../../../lib/api";
import { clp, num } from "../../../lib/flujo";
import { puedo } from "../../../lib/rol";
import { armarOrdenes, calcular } from "../acciones";
import { type Tablero, fecha, hora } from "../tablero";
import { Lista, type Sugerencia } from "./Lista";

type Salida = { corrida: { fecha_corte: string; creado_en: string } | null; sugerencias: Sugerencia[] };

export default async function Sugerencias({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string; filtro?: string }> }) {
  const { error, ok, filtro } = await searchParams;
  const [r, tab, puedeCalcular, puedeArmar, puedeCambiarModelo] = await Promise.all([
    llamarApi<Salida>("/api/v1/sugerencias"),
    llamarApi<Tablero>("/api/v1/indicadores/tablero"),
    puedo("productos.editar"),
    puedo("ordenes_compra.editar"),
    puedo("motor.editar"),
  ]);
  if (!r.ok) return <div className="aviso error"><p>{r.error.mensaje}</p></div>;
  if (!tab.ok) return <div className="aviso error"><p>{tab.error.mensaje}</p></div>;
  const { corrida, sugerencias } = r.datos;
  const s = tab.datos.semaforo;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Sugerencias</h1>
          {corrida && <p className="sec sin-margen">Datos al {fecha(corrida.fecha_corte)} · calculado a las {hora(corrida.creado_en)}</p>}
        </div>
        <div className="der">
          {puedeCalcular && (
            <form action={calcular.bind(null, "/sugerencias")}>
              <button className="btn sec2" type="submit">{corrida ? "Recalcular" : "Calcular"}</button>
            </form>
          )}
          {corrida && puedeArmar && (
            <form action={armarOrdenes}>
              <button className="btn sec2" type="submit">Crear OC con todo lo sugerido</button>
            </form>
          )}
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {!corrida && <p className="tarjeta">Aún no hay cálculo. <Link href="/datos">Sube tus datos</Link> y presiona Calcular.</p>}
      {corrida && s && (
        <>
          <div className="grid g3 mb">
            <section className="tarjeta destacada" aria-labelledby="c1">
              <h2 id="c1" className="etq">Cuánto comprar</h2>
              <div className="cifra">{clp(s.compra)}</div>
              <p className="sec sin-margen">{num(s.productos_compra, 0)} productos · {num(s.proveedores_compra, 0)} proveedores</p>
              <p className="sec sin-margen">Ya en una OC: {clp(s.ya_en_orden)}</p>
              <details className="ayuda"><summary>¿Qué es esto?</summary><p>Lo que te sugiere comprar Abasto hoy, más tus ajustes, a costo y sin IVA. No incluye lo que ya está en una OC.</p></details>
            </section>
            <section className="tarjeta" aria-labelledby="c2">
              <h2 id="c2" className="etq">Riesgo de quiebre</h2>
              <div className="cifra">{num(s.riesgo, 0)} productos</div>
              <p className="sec sin-margen">{num(s.en_cero, 0)} en cero hoy</p>
              <details className="ayuda"><summary>¿Qué es esto?</summary><p>Productos que se quedarían sin stock antes de que llegue un pedido hecho hoy.</p></details>
            </section>
            <section className="tarjeta" aria-labelledby="c3">
              <h2 id="c3" className="etq">Sobrestock</h2>
              <div className="cifra">{clp(s.plata_exceso)}</div>
              <p className="sec sin-margen">{num(s.sobrestock, 0)} productos con exceso</p>
              <details className="ayuda"><summary>¿Qué es esto?</summary><p>Lo que tienes más lo que viene, por sobre lo máximo que necesitas. Es plata parada.</p></details>
            </section>
          </div>
          <Lista sugerencias={sugerencias} filtro={filtro} puedeArmar={puedeArmar} puedeCambiarModelo={puedeCambiarModelo} />
        </>
      )}
    </>
  );
}
