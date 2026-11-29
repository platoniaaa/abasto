// /inicio con cálculo: primero la plata y la urgencia. Todo número sale de `GET /api/v1/indicadores/tablero` (el motor);
// aquí solo se le da formato y palabras.
import "./inicio.css";

import Link from "next/link";

import { clp, num } from "../../../lib/flujo";
import { IconoSemaforo } from "../IconoSemaforo";
import { type Tablero, fecha } from "../tablero";

type Semaforo = NonNullable<Tablero["semaforo"]>;
type Borrador = Tablero["borradores"][number];

/** Cuántas órdenes en borrador caben junto a la compra de la semana; el resto queda en Órdenes. */
const BORRADORES_A_LA_VISTA = 3;

const proveedores = (n: number) => (n === 1 ? "1 proveedor" : `${num(n, 0)} proveedores`);
const productos = (n: number) => (n === 1 ? "1 producto" : `${num(n, 0)} productos`);

/** «Esta semana compra $X a N proveedores», con las órdenes en borrador al lado: lo primero que se mira. */
export function CompraSemana({ s, borradores }: { s: Semaforo; borradores: Borrador[] }) {
  const hayCompra = s.compra > 0;
  const vista = borradores.slice(0, BORRADORES_A_LA_VISTA);
  return (
    <section className={borradores.length > 0 ? "tarjeta principal inicio-compra inicio-compra--con-ordenes" : "tarjeta principal inicio-compra"} aria-labelledby="t-comprar">
      <div className="inicio-compra__semana">
        {hayCompra ? (
          <h2 className="inicio-compra__titulo" id="t-comprar">
            Esta semana compra <span className="inicio-compra__cifra">{clp(s.compra)}</span> a {proveedores(s.proveedores_compra)}
          </h2>
        ) : (
          <h2 className="inicio-compra__titulo" id="t-comprar">
            Esta semana no hay compras nuevas que hacer
          </h2>
        )}
        <p className="inicio-compra__bajada">
          {hayCompra ? `Son ${productos(s.productos_compra)}, a costo y sin IVA.` : "Con lo que tienes y lo que viene en camino te alcanza por ahora."}
          {s.ya_en_orden > 0 && ` Ya tienes ${clp(s.ya_en_orden)} en órdenes de compra, que no se vuelven a contar.`}
        </p>
        <Link className="btn" href="/sugerencias">
          Ver qué comprar
        </Link>
      </div>
      {borradores.length > 0 && (
        <div className="inicio-compra__ordenes">
          <h3 className="inicio-compra__subtitulo">Órdenes en borrador</h3>
          <ul className="lista-limpia">
            {vista.map((o) => (
              <li className="fila-dato" key={o.id}>
                <div>
                  <Link href={`/ordenes/${o.id}`}>
                    <strong>OC N° {o.numero}</strong>
                  </Link>{" "}
                  a {o.proveedor}
                  <div className="sec">{o.sucursal}</div>
                </div>
                <span>{clp(o.total)}</span>
              </li>
            ))}
          </ul>
          {borradores.length > vista.length && (
            <p className="sin-margen">
              <Link href="/ordenes">Ver las {num(borradores.length, 0)} órdenes en borrador</Link>
            </p>
          )}
        </div>
      )}
    </section>
  );
}

function Luz({ color, n, titulo, detalle, href }: { color: "rojo" | "ambar" | "verde"; n: number; titulo: string; detalle: string | null; href: string }) {
  return (
    <Link className={`tarjeta luz ${color}`} href={href}>
      <IconoSemaforo color={color} />
      <div>
        <div className="n">{num(n, 0)}</div>
        <strong>{titulo}</strong>
        {detalle && <div className="sec">{detalle}</div>}
      </div>
    </Link>
  );
}

/** Lo que está por quebrarse y lo que sobra: el semáforo del stock, con la barra de cómo se reparte. */
export function SemaforoStock({ s }: { s: Semaforo }) {
  return (
    <section className="tarjeta inicio-bloque" aria-labelledby="t-sem">
      <h2 id="t-sem">Cómo está tu stock hoy</h2>
      <p className="sec">De tus {num(s.total, 0)} productos, cuántos están por quebrarse, cuántos te sobran y cuántos están bien.</p>
      <div className="barra-sem" role="img" aria-label={`${s.riesgo} por quebrarse, ${s.sobrestock} con stock de más, ${s.en_rango} en rango`}>
        <svg viewBox={`0 0 ${Math.max(s.total, 1)} 1`} preserveAspectRatio="none" aria-hidden="true">
          <rect x={0} y={0} width={s.riesgo} height={1} fill="#B3261E" />
          <rect x={s.riesgo} y={0} width={s.sobrestock} height={1} fill="#F2B134" />
          <rect x={s.riesgo + s.sobrestock} y={0} width={s.en_rango} height={1} fill="#1F7A4D" />
        </svg>
      </div>
      <div className="semaforo mt">
        <Luz color="rojo" n={s.riesgo} titulo="Por quebrarse" detalle={s.en_cero > 0 ? `${num(s.en_cero, 0)} ya están en cero` : null} href="/sugerencias?filtro=riesgo" />
        <Luz color="ambar" n={s.sobrestock} titulo="Te sobran" detalle={s.plata_exceso > 0 ? `${clp(s.plata_exceso)} de plata parada de más` : null} href="/sugerencias?filtro=sobrestock" />
        <Luz color="verde" n={s.en_rango} titulo="En rango" detalle="Ni falta ni sobra" href="/sugerencias?filtro=en_rango" />
      </div>
      <details className="ayuda">
        <summary>¿Qué es esto?</summary>
        <p>
          <strong>Rojo:</strong> productos que se quedarían sin stock antes de que llegue un pedido hecho hoy. <strong>Ámbar:</strong> lo que
          tienes más lo que viene supera lo máximo que necesitas. <strong>Verde:</strong> el resto.
        </p>
      </details>
    </section>
  );
}

/** Qué datos tiene Abasto: solo las filas que existen; sin stock ni ventas no se muestra nada. */
export function TusDatos({ t }: { t: Tablero }) {
  const filas: [string, string][] = [];
  if (t.datos.stock > 0) filas.push([`Stock al cierre del ${fecha(t.datos.stock_fecha)}`, `${num(t.datos.stock, 0)} filas`]);
  if (t.datos.ventas > 0) filas.push([`Ventas hasta el ${fecha(t.datos.ventas_hasta)}`, `${num(t.datos.ventas, 0)} filas`]);
  if (t.salud.total > 0 && t.salud.negativos > 0) {
    filas.push(["Productos con stock negativo en la última foto", `${num(t.salud.negativos, 0)} de ${num(t.salud.total, 0)}`]);
  }
  if (filas.length === 0) return null;
  return (
    <section className="tarjeta suave inicio-bloque" aria-labelledby="t-datos">
      <h2 id="t-datos">Tus datos</h2>
      <ul className="lista-limpia">
        {filas.map(([rotulo, dato]) => (
          <li className="fila-dato" key={rotulo}>
            <span>{rotulo}</span>
            <span>{dato}</span>
          </li>
        ))}
      </ul>
      <p className="sin-margen mt">
        <Link className="btn sec2" href="/datos">
          Subir la carga del día
        </Link>
      </p>
    </section>
  );
}
