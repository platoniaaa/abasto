import Link from "next/link";

import { AvisoInvitacion } from "../../../componentes/acceso/AvisoInvitacion";
import { llamarApi } from "../../../lib/api";
import { sesionActual } from "../../../lib/auth/sesion";
import { clp, num } from "../../../lib/flujo";
import { type Ahorro, SeccionAhorro } from "../abastin/Ahorro";
import { MensajeMatutino } from "../abastin/Matutino";
import { PasoWhatsapp } from "../abastin/PasoWhatsapp";
import { AbastinPropone } from "../abastin/Resumen";
import { calcular } from "../acciones";
import { IconoSemaforo } from "../IconoSemaforo";
import { type Tablero, TEXTO_SALUD, fecha, hora } from "../tablero";

function Insignia({ tablero }: { tablero: Tablero }) {
  const color = tablero.salud.color;
  return (
    <span className={`chip ${color}`} title="Insignia de salud de datos">
      <IconoSemaforo color={color === "amarillo" ? "ambar" : color} />
      {TEXTO_SALUD[color]}
    </span>
  );
}

function Luz({ color, clase, n, titulo, detalle, href, destino }: { color: "rojo" | "ambar" | "verde"; clase: string; n: number; titulo: string; detalle: string; href: string; destino: string }) {
  return (
    <Link className={`tarjeta luz ${clase}`} href={href}>
      <IconoSemaforo color={color} />
      <div>
        <div className="n">{num(n, 0)}</div>
        <strong>{titulo}</strong>
        <div className="sec">{detalle}</div>
        <span className="sec">Ver en {destino} →</span>
      </div>
    </Link>
  );
}

export default async function Inicio({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string; aviso?: string; ahorro?: string }> }) {
  const { error, ok, aviso, ahorro } = await searchParams;
  const calcularAhorro = ahorro === "calcular";
  const [r, sesion, rAhorro] = await Promise.all([
    llamarApi<Tablero>("/api/v1/indicadores/tablero"),
    sesionActual(),
    llamarApi<Ahorro>(calcularAhorro ? "/api/v1/ahorro" : "/api/v1/ahorro?en_cache=true"),
  ]);
  if (!r.ok) return <div className="aviso error"><p>{r.error.mensaje}</p></div>;
  const t = r.datos;
  const nombre = sesion?.nombre.split(" ")[0] ?? "";
  const s = t.semaforo;
  const cargado = t.datos.ventas > 0 && t.datos.stock > 0;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Hola, {nombre}</h1>
          <p className="sec sin-margen">
            {t.corrida ? `Datos al ${fecha(t.corrida.fecha_corte)} · calculado a las ${hora(t.corrida.creado_en)}` : "Todavía no hay cálculo"}
          </p>
        </div>
        <div className="der">
          <Insignia tablero={t} />
        </div>
      </div>
      <AvisoInvitacion aviso={aviso} />
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      <PasoWhatsapp variante="recordatorio" />
      <MensajeMatutino />
      <AbastinPropone />
      {!s && (
        <section className="tarjeta destacada mb">
          <h2>{cargado ? "Tus datos están listos" : "Primero, tus datos"}</h2>
          <p>{cargado ? "Calcula para ver qué comprar, cuánto y cuándo." : "Sube tus planillas de proveedores, productos, ventas y stock."}</p>
          {cargado ? (
            <form action={calcular.bind(null, "/inicio")}>
              <button className="btn" type="submit">Calcular</button>
            </form>
          ) : (
            <Link className="btn" href="/datos">Subir mis datos</Link>
          )}
        </section>
      )}
      {s && (
        <>
          <section className="tarjeta mb" aria-labelledby="t-sem">
            <h2 id="t-sem">Cómo está tu stock hoy</h2>
            <p className="sec">{num(s.total, 0)} productos en tu bodega. Cada uno cae en un solo color.</p>
            <div className="barra-sem" role="img" aria-label={`${s.riesgo} en riesgo de quiebre, ${s.sobrestock} con sobrestock, ${s.en_rango} en rango`}>
              <svg viewBox={`0 0 ${Math.max(s.total, 1)} 1`} preserveAspectRatio="none" aria-hidden="true">
                <rect x={0} y={0} width={s.riesgo} height={1} fill="#B3261E" />
                <rect x={s.riesgo} y={0} width={s.sobrestock} height={1} fill="#F2B134" />
                <rect x={s.riesgo + s.sobrestock} y={0} width={s.en_rango} height={1} fill="#1F7A4D" />
              </svg>
            </div>
            <div className="semaforo mt">
              <Luz color="rojo" clase="rojo" n={s.riesgo} titulo="En riesgo de quiebre" detalle={`${num(s.en_cero, 0)} en cero hoy`} href="/sugerencias?filtro=riesgo" destino="Sugerencias" />
              <Luz color="ambar" clase="ambar" n={s.sobrestock} titulo="Con sobrestock" detalle={`${clp(s.plata_exceso)} de plata parada de más`} href="/indicadores" destino="Indicadores" />
              <Luz color="verde" clase="verde" n={s.en_rango} titulo="En rango" detalle="Ni falta ni sobra" href="/sugerencias?filtro=todo" destino="Sugerencias" />
            </div>
            <details className="ayuda">
              <summary>¿Qué es esto?</summary>
              <p>
                <strong>Rojo:</strong> productos que se quedarían sin stock antes de que llegue un pedido hecho hoy. <strong>Ámbar:</strong> lo que tienes más lo que viene supera lo máximo que necesitas. <strong>Verde:</strong> el resto.
              </p>
            </details>
          </section>
          <div className="grid g2">
            <section className="tarjeta destacada" aria-labelledby="t-comprar">
              <h2 id="t-comprar">Cuánto comprar</h2>
              <div className="cifra">{clp(s.compra)}</div>
              <p className="sec">
                {num(s.productos_compra, 0)} productos · {num(s.proveedores_compra, 0)} proveedores · Ya en una OC: {clp(s.ya_en_orden)}
              </p>
              <Link className="btn" href="/sugerencias">Ver sugerencias</Link>
            </section>
            <section className="tarjeta" aria-labelledby="t-aprobar">
              <h2 id="t-aprobar">Órdenes en borrador</h2>
              {t.borradores.length === 0 && <p className="sec">No tienes órdenes de compra en borrador.</p>}
              <ul className="lista-limpia">
                {t.borradores.map((o) => (
                  <li className="fila-dato" key={o.id}>
                    <div>
                      <strong>OC N° {o.numero}</strong> · {o.proveedor}
                      <div className="sec">{o.sucursal} · total neto {clp(o.total)}</div>
                    </div>
                    <Link className="btn sec2 peq" href={`/ordenes/${o.id}`}>Ver</Link>
                  </li>
                ))}
              </ul>
            </section>
          </div>
          <div className="mt">
            <SeccionAhorro r={rAhorro} calcular={calcularAhorro} />
          </div>
        </>
      )}
      <section className="tarjeta mt" aria-labelledby="t-datos">
        <h2 id="t-datos">Tus datos</h2>
        <ul className="lista-limpia">
          <li className="fila-dato"><span>Stock al cierre del {fecha(t.datos.stock_fecha)}</span><span>{num(t.datos.stock, 0)} filas</span></li>
          <li className="fila-dato"><span>Ventas hasta el {fecha(t.datos.ventas_hasta)}</span><span>{num(t.datos.ventas, 0)} filas</span></li>
          <li className="fila-dato">
            <span>Productos con stock negativo en la última foto</span>
            <span>{num(t.salud.negativos, 0)} de {num(t.salud.total, 0)} ({num(t.salud.fraccion_negativos * 100, 1)}%)</span>
          </li>
        </ul>
        <p className="sin-margen mt"><Link className="btn sec2" href="/datos">Subir la carga del día</Link></p>
      </section>
    </>
  );
}
