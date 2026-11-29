// «Lo que habrías ahorrado» (confianza T6): las cuatro partes por separado. Cada una muestra su número y una frase que lo
// explica; la cuenta queda en «¿Cómo se calcula?». Todos los números salen del motor por `GET /api/v1/ahorro`; aquí solo se les
// da formato. Nunca se suman en un solo número.
import "./ahorro.css";

import Link from "next/link";

import type { components } from "../../../api/esquema";
import type { RespuestaApi } from "../../../lib/api";
import { clp, num } from "../../../lib/flujo";

export type Ahorro = components["schemas"]["AhorroSalida"];
type Parte = components["schemas"]["ParteAhorro"];
type NombreParte = Parte["parte"];

export const TITULO_AHORRO = "Lo que habrías ahorrado";
export const BOTON_CALCULAR = "Calcular lo que habrías ahorrado";
export const SIN_ACTIVIDAD = "Todavía no hay sugerencias ni pedidos este mes: cuando los haya, te digo cuántas horas te ahorras.";
export const COMO_SE_CALCULA = "¿Cómo se calcula?";

/** Qué cifra es cada parte. Cuando falta el dato, este nombre va en lugar del número: así se sabe a cuál le falta qué. */
export const NOMBRE_PARTE: Record<NombreParte, string> = {
  quiebres: "Días sin stock evitados",
  inmovilizado: "Plata parada de menos",
  horas: "Horas que te ahorras al mes",
  costo_pedidos: "Ahorro en tus pedidos",
};

/** La cuenta de cada parte, en palabras; después van los números del motor (`formula_con_numeros`). */
const CUENTA: Record<NombreParte, string> = {
  quiebres: "Los días sin stock que tuviste de verdad, menos los que habrías tenido comprando lo que sugiere Abasto:",
  inmovilizado: "La plata parada que tuviste en promedio, menos la que habrías tenido comprando lo que sugiere Abasto:",
  horas: "Los productos que revisas y los pedidos que armas al mes, por los minutos que toma cada uno a mano, en horas:",
  costo_pedidos: "Lo que te cuesta al año pedir como pides hoy, menos lo que costaría pedir cada cuánto conviene, sumado por proveedor:",
};

/** Primero lo que más le importa al dueño: los quiebres y la plata; después las horas. */
const ORDEN: NombreParte[] = ["quiebres", "inmovilizado", "horas"];

function dias(n: number): string {
  return n === 1 ? "1 día" : `${num(n, 0)} días`;
}

/** El número grande y la frase que lo explica; `null` si la parte no tiene dato (se muestra su `texto_falta`). */
export function cifraDe(p: Parte): { numero: string; texto: string } | null {
  if (p.valor === null) return null;
  switch (p.parte) {
    case "horas":
      if (p.valor === 0) return null; // sin productos ni pedidos en el mes: se muestra SIN_ACTIVIDAD
      return { numero: `${num(p.valor, 1)} horas`, texto: "al mes en revisar y pedir" };
    case "quiebres":
      return { numero: dias(p.valor), texto: "sin stock evitados en los últimos 3 meses" };
    case "inmovilizado":
      return { numero: clp(p.valor), texto: "menos de plata parada en bodega, en promedio" };
    case "costo_pedidos":
      return { numero: `${clp(p.valor)} al año`, texto: "que podrías ahorrar pidiendo cada cuánto conviene" };
  }
}

/** La frase completa de una parte («28 días sin stock evitados en los últimos 3 meses»); `null` si no tiene dato. */
export function frase(p: Parte): string | null {
  const c = cifraDe(p);
  return c === null ? null : `${c.numero} ${c.texto}`;
}

function ParteAhorro({ p }: { p: Parte }) {
  const cifra = cifraDe(p);
  const sinActividad = p.parte === "horas" && p.valor === 0;
  return (
    <li className="ahorro-parte">
      {cifra ? (
        <p className="ahorro-parte__cifra">
          <strong className="ahorro-parte__numero">{cifra.numero}</strong> <span className="ahorro-parte__texto">{cifra.texto}</span>
        </p>
      ) : (
        <>
          <p className="ahorro-parte__nombre">{NOMBRE_PARTE[p.parte]}</p>
          <p className="ahorro-parte__falta">
            {sinActividad ? SIN_ACTIVIDAD : p.texto_falta}
            {!sinActividad && (p.falta === "costo_pedir" || p.falta === "frecuencia_actual") ? (
              <>
                {" "}
                <Link href="/proveedores">Ir a Proveedores</Link>
              </>
            ) : null}
          </p>
        </>
      )}
      {p.texto_sin_ganancia && (
        <p className="ahorro-parte__nota">
          <span className="chip amarillo">{p.texto_sin_ganancia}</span>
        </p>
      )}
      {p.provisional && <p className="ahorro-parte__nota sec">Es provisional: sale de productos con pocos meses de ventas.</p>}
      {cifra && (
        <details className="ayuda">
          <summary>{COMO_SE_CALCULA}</summary>
          <p>
            {CUENTA[p.parte]} <span className="ahorro-parte__cuenta">{p.formula_con_numeros}</span>
            {p.origen && <span className="ahorro-parte__origen">{p.origen}.</span>}
          </p>
        </details>
      )}
    </li>
  );
}

/** La tarjeta con las partes del pasado y, aparte, el ahorro a futuro en pedidos. */
export function TarjetaAhorro({ a }: { a: Ahorro }) {
  const pasado = ORDEN.flatMap((nombre) => a.partes.filter((p) => p.parte === nombre));
  const futuro = a.partes.filter((p) => p.parte === "costo_pedidos");
  return (
    <section className="tarjeta ahorro" aria-labelledby="t-ahorro">
      <h2 id="t-ahorro">{TITULO_AHORRO}</h2>
      {pasado.length > 0 && (
        <ul className="ahorro__partes">
          {pasado.map((p) => (
            <ParteAhorro key={p.parte} p={p} />
          ))}
        </ul>
      )}
      {futuro.length > 0 && (
        <>
          <h3 className="ahorro__futuro">A futuro</h3>
          <ul className="ahorro__partes">
            {futuro.map((p) => (
              <ParteAhorro key={p.parte} p={p} />
            ))}
          </ul>
        </>
      )}
      <p className="ahorro__leyenda">
        {a.leyenda} {a.nota}
      </p>
    </section>
  );
}

/** Sin la prueba con el pasado en caché, el tablero no la dispara (tarda): ofrece calcularla, con lo que la persona va a ver. */
export function CalcularAhorro({ href }: { href: string }) {
  return (
    <section className="tarjeta ahorro" aria-labelledby="t-ahorro">
      <h2 id="t-ahorro">{TITULO_AHORRO}</h2>
      <p>
        Repaso tus últimos 3 meses con tus ventas reales y te digo cuántos días sin stock y cuánta plata parada te habrías ahorrado
        comprando lo que sugiere Abasto. Toma unos segundos.
      </p>
      <Link className="btn sec2" href={href}>
        {BOTON_CALCULAR}
      </Link>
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
