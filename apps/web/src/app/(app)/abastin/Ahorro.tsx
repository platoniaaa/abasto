// «Lo que habrías ahorrado» (confianza T6): las cuatro partes por separado, cada una con su «¿Cómo lo calculé?». Todos los
// números salen del motor por `GET /api/v1/ahorro`; aquí solo se les da formato. Nunca se suman en un solo número.
import Link from "next/link";

import type { components } from "../../../api/esquema";
import type { RespuestaApi } from "../../../lib/api";
import { clp, num } from "../../../lib/flujo";

export type Ahorro = components["schemas"]["AhorroSalida"];
type Parte = components["schemas"]["ParteAhorro"];

export const TITULO_AHORRO = "Lo que habrías ahorrado";
export const BOTON_CALCULAR = "Calcular lo que habrías ahorrado";
export const SIN_ACTIVIDAD = "Todavía no hay sugerencias ni pedidos este mes: cuando los haya, te digo cuántas horas te ahorras.";

function dias(n: number): string {
  return n === 1 ? "1 día" : `${num(n, 0)} días`;
}

/** La frase de cada parte con su número; `null` si la parte no tiene dato (se muestra su `texto_falta`). */
export function frase(a: Ahorro, p: Parte): string | null {
  if (p.valor === null) return null;
  switch (p.parte) {
    case "horas":
      if (p.valor === 0) return null; // sin productos ni pedidos en el mes: se muestra SIN_ACTIVIDAD
      return `Unas ${num(p.valor, 1)} horas al mes en revisar y pedir (calculo ${num(a.minutos_por_producto, 1)} min por producto y ${num(a.minutos_por_pedido, 1)} min por pedido)`;
    case "quiebres":
      return `${dias(p.valor)} sin stock evitados en los últimos 3 meses`;
    case "inmovilizado":
      return `${clp(p.valor)} menos de plata parada en bodega, en promedio`;
    case "costo_pedidos":
      return `Podrías ahorrar unos ${clp(p.valor)} al año pidiendo cada cuánto conviene`;
  }
}

function Linea({ a, p }: { a: Ahorro; p: Parte }) {
  const texto = frase(a, p);
  const sinActividad = p.parte === "horas" && p.valor === 0;
  return (
    <li className="fila-dato">
      <div>
        {sinActividad ? (
          <span className="sec">{SIN_ACTIVIDAD}</span>
        ) : texto === null ? (
          <span className="sec">
            {p.texto_falta}
            {p.falta === "costo_pedir" || p.falta === "frecuencia_actual" ? (
              <> <Link href="/proveedores">Ir a Proveedores</Link></>
            ) : null}
          </span>
        ) : (
          <strong>{texto}</strong>
        )}
        {p.texto_sin_ganancia && <div><span className="chip amarillo">{p.texto_sin_ganancia}</span></div>}
        {p.provisional && <div className="sec">Es provisional: sale de productos con pocos meses de ventas.</div>}
        {texto !== null && (
          <details className="ayuda">
            <summary>¿Cómo lo calculé?</summary>
            <p className="sin-margen"><code>{p.formula}</code></p>
            <p className="sin-margen"><code>{p.formula_con_numeros}</code></p>
            <p className="sec sin-margen">{p.origen}</p>
          </details>
        )}
      </div>
    </li>
  );
}

/** La tarjeta con las partes del pasado y, aparte, el ahorro a futuro en pedidos. */
export function TarjetaAhorro({ a }: { a: Ahorro }) {
  const pasado = a.partes.filter((p) => p.parte !== "costo_pedidos");
  const futuro = a.partes.filter((p) => p.parte === "costo_pedidos");
  return (
    <section className="tarjeta mb" aria-labelledby="t-ahorro">
      <h2 id="t-ahorro">{TITULO_AHORRO}</h2>
      <ul className="lista-limpia">
        {pasado.map((p) => <Linea key={p.parte} a={a} p={p} />)}
      </ul>
      {futuro.length > 0 && (
        <>
          <h3>A futuro</h3>
          <ul className="lista-limpia">
            {futuro.map((p) => <Linea key={p.parte} a={a} p={p} />)}
          </ul>
        </>
      )}
      <p className="sec">{a.nota}</p>
      <p className="sec sin-margen">{a.leyenda}</p>
    </section>
  );
}

/** Sin la prueba con el pasado en caché, el tablero no la dispara (tarda): ofrece calcularla. */
export function CalcularAhorro({ href }: { href: string }) {
  return (
    <section className="tarjeta mb" aria-labelledby="t-ahorro">
      <h2 id="t-ahorro">{TITULO_AHORRO}</h2>
      <p className="sec">Pruebo tus últimos 3 meses con tus ventas reales. Toma unos segundos.</p>
      <Link className="btn sec2" href={href}>{BOTON_CALCULAR}</Link>
    </section>
  );
}

/** En el tablero: la tarjeta si la prueba con el pasado está en caché, si no el botón; un error solo si la persona apretó
 * «Calcular». */
export function SeccionAhorro({ r, calcular }: { r: RespuestaApi<Ahorro>; calcular: boolean }) {
  if (!r.ok) return calcular ? <div className="aviso error" role="alert"><p>{r.error.mensaje}</p></div> : null;
  if (!r.datos.disponible) return <CalcularAhorro href="/inicio?ahorro=calcular#t-ahorro" />;
  return <TarjetaAhorro a={r.datos} />;
}
