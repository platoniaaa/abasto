import type { Metadata } from "next";

import { EstadoVacio } from "../../../componentes/EstadoVacio";
import { llamarApi } from "../../../lib/api";
import { clp, num } from "../../../lib/flujo";
import { puedo } from "../../../lib/rol";
import { armarOrdenes, calcular } from "../acciones";
import { hora24 } from "../../../lib/formato";
import { type Tablero, fecha } from "../tablero";
import { Lista, type Sugerencia } from "./Lista";

export const metadata: Metadata = { title: "Sugerencias" };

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
  const d = tab.datos.datos;
  const cargado = d.proveedores > 0 && d.productos > 0 && d.ventas > 0 && d.stock > 0;
  // Sin cálculo y con los datos listos, el botón de calcular va con Abastín (uno solo en la pantalla).
  const calcularEnVacio = !corrida && cargado && puedeCalcular;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Sugerencias</h1>
          {corrida && (
            <p className="sec sin-margen">
              Con tus datos al {fecha(corrida.fecha_corte)}. Calculado a las {hora24(corrida.creado_en)}.
            </p>
          )}
        </div>
        <div className="der">
          {puedeCalcular && corrida && (
            <form action={calcular.bind(null, "/sugerencias")}>
              <button className="btn sec2" type="submit">Recalcular</button>
            </form>
          )}
          {corrida && puedeArmar && (
            <form action={armarOrdenes}>
              <button className="btn" type="submit">Crear OC con todo lo sugerido</button>
            </form>
          )}
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {!corrida && !cargado && (
        <EstadoVacio
          titulo="Todavía no tengo tus planillas"
          mensaje="Sube tus proveedores, productos, ventas y stock, y te digo qué comprar, cuánto y a quién."
          accion={{ texto: "Subir mis planillas", href: "/datos" }}
        />
      )}
      {!corrida && cargado && (
        <div className="sug-vacio">
          <EstadoVacio
            titulo="Tus planillas están listas"
            mensaje={puedeCalcular ? "Calcula y te muestro qué comprar esta semana." : "Pídele a un Administrador que calcule tus compras."}
          />
          {calcularEnVacio && (
            <form className="sug-vacio__calcular" action={calcular.bind(null, "/sugerencias")}>
              <button className="btn" type="submit">
                Calcular mis compras
              </button>
            </form>
          )}
        </div>
      )}
      {corrida && s && (
        <>
          <div className="grid g3 mb sug-cifras">
            <section className="tarjeta destacada" aria-labelledby="c1">
              <h2 id="c1" className="etq">Cuánto comprar</h2>
              <div className="cifra">{s.compra > 0 ? clp(s.compra) : "Nada nuevo"}</div>
              {s.ya_en_orden > 0 && <p className="sec sin-margen">Ya tienes {clp(s.ya_en_orden)} en órdenes de compra.</p>}
              <details className="ayuda"><summary>¿Qué es esto?</summary><p>Lo que te sugiere comprar Abasto hoy, más tus ajustes, a costo y sin IVA. No incluye lo que ya está en una OC.</p></details>
            </section>
            <section className="tarjeta" aria-labelledby="c2">
              <h2 id="c2" className="etq">Riesgo de quiebre</h2>
              <div className="cifra">{num(s.riesgo, 0)} {s.riesgo === 1 ? "producto" : "productos"}</div>
              <p className="sec sin-margen">{num(s.en_cero, 0)} en cero hoy</p>
              <details className="ayuda"><summary>¿Qué es esto?</summary><p>Productos que se quedarían sin stock antes de que llegue un pedido hecho hoy.</p></details>
            </section>
            <section className="tarjeta" aria-labelledby="c3">
              <h2 id="c3" className="etq">Sobrestock</h2>
              <div className="cifra">{clp(s.plata_exceso)}</div>
              <p className="sec sin-margen">{num(s.sobrestock, 0)} {s.sobrestock === 1 ? "producto" : "productos"} con exceso</p>
              <details className="ayuda"><summary>¿Qué es esto?</summary><p>Lo que tienes más lo que viene, por sobre lo máximo que necesitas. Es plata parada.</p></details>
            </section>
          </div>
          <Lista sugerencias={sugerencias} filtro={filtro} puedeArmar={puedeArmar} puedeCambiarModelo={puedeCambiarModelo} />
        </>
      )}
    </>
  );
}
