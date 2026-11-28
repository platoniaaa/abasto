// «Desde que compras con Abasto» (spec 2026-11-27; 04 RF-IND-014 y RF-IND-015): lo que de verdad cambió contra la línea base,
// con los números de `GET /api/v1/ahorro/medido`. Aquí solo se les da formato: nunca se suman en un solo número, la
// disponibilidad va junto al inventario y cada cifra trae su «¿De dónde sale?».
import Link from "next/link";

import type { components } from "../../../api/esquema";
import { clp, num } from "../../../lib/flujo";
import { fecha } from "../../../lib/formato";

export type AhorroMedido = components["schemas"]["AhorroMedidoSalida"];
type Parte = AhorroMedido["partes"][number];

export const TITULO_AHORRO_MEDIDO = "Desde que compras con Abasto";
const SIN_PEDIDOS = "No aprobaste ni enviaste pedidos desde las sugerencias en este período.";
const ROTULO: Record<Parte["rotulo"], string> = {
  "en el período": "En el período",
  "una sola vez": "Una sola vez",
  "al año": "Al año",
  "al mes": "Al mes",
};

function dias(n: number): string {
  return n === 1 ? "1 día" : `${num(n, 0)} días`;
}

const pct = (f: number) => `${num(f * 100, 1)}%`;
const conSigno = (n: number) => (n > 0 ? `+${num(n, 1)}` : n < 0 ? `−${num(-n, 1)}` : "0");

/** La frase de cada parte; `null` si no tiene dato (se muestra `falta`). Lo que salió peor lo dice `texto_aviso`. */
export function frase(p: Parte): string | null {
  if (p.valor === null) return null;
  if (p.sin_ganancia) return p.texto_aviso;
  switch (p.parte) {
    case "quiebres":
      return p.valor > 0 ? `${dias(p.valor)} sin stock evitados` : "Los mismos días sin stock que en tu línea base";
    case "inmovilizado":
      if (p.valor === 0) return "Tu inventario está igual que en tu línea base, comparado con tus ventas";
      return p.es_ahorro ? `${clp(p.valor)} menos de plata parada` : `${clp(p.valor)} menos de inventario`;
    case "costo_mantener":
      return `Te ahorras unos ${clp(p.valor)} al año en mantener inventario`;
    case "horas":
      return p.valor > 0 ? `Unas ${num(p.valor, 1)} horas al mes en armar pedidos` : SIN_PEDIDOS;
  }
}

function Linea({ p, m }: { p: Parte; m: AhorroMedido }) {
  const texto = frase(p);
  const s = m.supuestos;
  return (
    <li className="fila-dato" data-parte={p.parte}>
      <div>
        {texto === null ? <span className="sec">{p.falta}</span> : <strong>{texto}</strong>}
        <div className="acciones-fila">
          <span className="chip neutro">{ROTULO[p.rotulo]}</span>
          {p.estimado && <span className="chip neutro">Estimado</span>}
        </div>
        {p.texto_aviso && !p.sin_ganancia && <div><span className="chip amarillo">{p.texto_aviso}</span></div>}
        {p.rango && (
          <div className="sec">
            Entre {clp(p.rango[0])} y {clp(p.rango[1])}, según cuánto te cueste mantenerlo (de 15% a 35% al año).
          </div>
        )}
        {texto !== null && p.formula_con_numeros && (
          <details className="ayuda">
            <summary>¿De dónde sale?</summary>
            <p className="sin-margen"><code>{p.formula}</code></p>
            <p className="sin-margen"><code>{p.formula_con_numeros}</code></p>
            <p className="sec sin-margen">{p.origen}</p>
            {s && m.antes && m.ahora && (
              <p className="sec sin-margen">
                {num(s.pares_panel, 0)} productos en los dos períodos (línea base del {fecha(m.antes.desde)} al{" "}
                {fecha(m.antes.hasta)}; ahora del {fecha(m.ahora.desde)} al {fecha(m.ahora.hasta)}). {s.costos}
              </p>
            )}
          </details>
        )}
      </div>
    </li>
  );
}

function Comparacion({ m }: { m: AhorroMedido }) {
  const { antes, ahora } = m;
  if (!antes || !ahora) return null;
  const disp =
    antes.disponibilidad !== null && ahora.disponibilidad !== null
      ? `${pct(antes.disponibilidad)} → ${pct(ahora.disponibilidad)}`
      : "—";
  const doi =
    antes.dias_inventario !== null && ahora.dias_inventario !== null
      ? `${num(antes.dias_inventario, 1)} → ${num(ahora.dias_inventario, 1)} días`
      : "—";
  return (
    <ul className="lista-limpia">
      <li className="fila-dato">
        <span>Disponibilidad (días con stock de lo que vendes)</span>
        <span>
          {disp}
          {m.cambio_disponibilidad_pp !== null && <> ({conSigno(m.cambio_disponibilidad_pp)} pp)</>}
        </span>
      </li>
      <li className="fila-dato">
        <span>Días de inventario (para cuántos días hábiles de venta te alcanza)</span>
        <span>
          {doi}
          {m.cambio_dias_inventario_pct !== null && <> ({conSigno(m.cambio_dias_inventario_pct)}%)</>}
        </span>
      </li>
    </ul>
  );
}

/** La sección debajo de los indicadores: lo medido o, sin datos suficientes, el motivo y ningún número. */
export function SeccionAhorroMedido({ m }: { m: AhorroMedido }) {
  return (
    <section className="tarjeta mb" aria-labelledby="t-ahorro-medido">
      <h2 id="t-ahorro-medido">{TITULO_AHORRO_MEDIDO}</h2>
      {m.estado !== "medido" ? (
        <p className="sec">
          {m.texto}
          {m.estado === "sin_uso" && <> <Link href="/sugerencias">Ir a Sugerencias</Link></>}
        </p>
      ) : (
        <>
          <p className="sec">Comparo tu línea base con lo que pasó desde tu primer pedido desde las sugerencias, con tus datos.</p>
          <Comparacion m={m} />
          <ul className="lista-limpia">
            {m.partes.map((p) => <Linea key={p.parte} p={p} m={m} />)}
          </ul>
          {m.avisos.map((a) => <p className="sec" key={a}>{a}</p>)}
        </>
      )}
    </section>
  );
}
