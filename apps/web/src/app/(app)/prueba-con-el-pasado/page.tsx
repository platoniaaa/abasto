import type { Metadata } from "next";
import { ChevronLeft } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import type { components } from "../../../api/esquema";
import { EstadoVacio } from "../../../componentes/EstadoVacio";
import { llamarApi } from "../../../lib/api";
import { clp, num } from "../../../lib/flujo";
import { puedo } from "../../../lib/rol";
import { type Ahorro, TarjetaAhorro } from "../abastin/Ahorro";

export const metadata: Metadata = { title: "Prueba con el pasado" };

export type Simulacion = components["schemas"]["SimulacionSalida"];
type Producto = components["schemas"]["ProductoSimulacion"];

export const NOTA_APROBACION = "Abasto sugiere, tú decides: nada se pide sin tu aprobación.";

/** 2026-07-30 → 30-07-2026. */
export function fecha(iso: string): string {
  const [a, m, d] = iso.split("-");
  return `${d}-${m}-${a}`;
}

function Mejor({ real, abasto }: { real: number | null; abasto: number }) {
  if (real === null) return null;
  if (abasto < real) return <span className="chip verde">Mejor con Abasto</span>;
  if (abasto > real) return <span className="chip amarillo">En esto no habrías ganado</span>;
  return <span className="chip neutro">Igual</span>;
}

/** Cuando no todos los productos probados tienen el dato real con que comparar. */
export function avisoComparables(n: number, evaluables: number, que: string): string | null {
  if (n >= evaluables) return null;
  const motivo = "no tengo fotos de stock suficientes";
  if (n === 0) return `No puedo comparar ${que}: ${motivo} de lo que pasó.`;
  const cuantos = n === 1 ? "1 producto" : `${num(n, 0)} productos`;
  return `Comparo ${que} solo de ${cuantos}: de los demás ${motivo}.`;
}

function dias(n: number | null): string {
  if (n === null) return "sin dato";
  return n === 1 ? "1 día" : `${num(n, 0)} días`;
}

function Comparacion({ s }: { s: Simulacion }) {
  const filas: { etiqueta: string; real: string; abasto: string; mejor: ReactNode }[] = [
    {
      etiqueta: "Días sin stock",
      real: dias(s.n_comparables_quiebre ? s.dias_quiebre_real : null),
      abasto: dias(s.n_comparables_quiebre ? s.dias_quiebre_abasto : null),
      mejor: s.n_comparables_quiebre ? <Mejor real={s.dias_quiebre_real} abasto={s.dias_quiebre_abasto} /> : null,
    },
    {
      etiqueta: "Plata inmovilizada promedio",
      real: s.n_comparables_inmovilizado ? clp(s.inmovilizado_real_clp) : "sin dato",
      abasto: s.n_comparables_inmovilizado ? clp(s.inmovilizado_abasto_clp) : "sin dato",
      mejor: s.n_comparables_inmovilizado ? <Mejor real={s.inmovilizado_real_clp} abasto={s.inmovilizado_abasto_clp} /> : null,
    },
    {
      etiqueta: "Pedidos",
      real: s.pedidos_reales === null ? "sin dato" : num(s.pedidos_reales, 0),
      abasto: num(s.pedidos_abasto, 0),
      mejor: null,
    },
  ];
  return (
    <div className="tabla-cont">
      <table>
        <thead>
          <tr><th scope="col"></th><th scope="col" className="num">Lo que pasó</th><th scope="col" className="num">Con Abasto</th><th scope="col"></th></tr>
        </thead>
        <tbody>
          {filas.map((f) => (
            <tr key={f.etiqueta}>
              <th scope="row">{f.etiqueta}</th>
              <td className="num">{f.real}</td>
              <td className="num">{f.abasto}</td>
              <td>{f.mejor}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Productos({ productos }: { productos: Producto[] }) {
  return (
    <div className="tabla-cont">
      <table>
        <thead>
          <tr>
            <th scope="col">Producto</th>
            <th scope="col" className="num">Días sin stock: lo que pasó</th>
            <th scope="col" className="num">Con Abasto</th>
            <th scope="col" className="num">Plata parada: lo que pasó</th>
            <th scope="col" className="num">Con Abasto</th>
          </tr>
        </thead>
        <tbody>
          {productos.map((p) => (
            <tr key={`${p.producto_id}-${p.sucursal_id}`}>
              <th scope="row">
                {p.descripcion ?? p.codigo}
                <span className="sec cod">
                  {p.descripcion ? p.codigo : ""}
                  {p.sucursal ? `${p.descripcion ? ", " : ""}${p.sucursal}` : ""}
                </span>
              </th>
              <td className="num">{dias(p.dias_quiebre_real)}</td>
              <td className="num">{dias(p.dias_quiebre_abasto)}</td>
              <td className="num">{p.inmovilizado_real_clp === null ? "sin dato" : clp(p.inmovilizado_real_clp)}</td>
              <td className="num">{clp(p.inmovilizado_abasto_clp)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** «Si hubieras seguido a Abasto los últimos 3 meses» (confianza T5): todo número sale del motor, por la API. */
export default async function PruebaConElPasado() {
  const [r, puedeCargar] = await Promise.all([llamarApi<Simulacion>("/api/v1/simulacion"), puedo("productos.editar")]);
  const volver = (
    <Link className="volver" href="/sugerencias">
      <ChevronLeft size={20} strokeWidth={1.75} aria-hidden="true" />
      Sugerencias
    </Link>
  );
  if (!r.ok) {
    return (
      <>
        {volver}
        <h1>Si hubieras seguido a Abasto los últimos 3 meses</h1>
        {/* Sin ventas cargadas la API responde VALIDACION: no es una falla, es lo que falta para empezar. */}
        {r.error.codigo === "VALIDACION" ? (
          <EstadoVacio titulo="Todavía no puedo probar con tu pasado" mensaje={r.error.mensaje} accion={puedeCargar ? { texto: "Subir mis ventas", href: "/datos" } : undefined} />
        ) : (
          <div className="aviso error" role="alert"><p>{r.error.mensaje}</p></div>
        )}
      </>
    );
  }
  const s = r.datos;
  // La simulación ya quedó en caché: el ahorro la reutiliza sin volver a simular.
  const a = s.suficiente ? await llamarApi<Ahorro>("/api/v1/ahorro?en_cache=true") : null;
  return (
    <>
      {volver}
      <div className="encabezado">
        <div>
          <h1>{s.titulo}</h1>
          {s.suficiente && <p className="sec sin-margen">Del {fecha(s.desde)} al {fecha(s.hasta)}, con {s.n_evaluables} de tus productos de más valor.</p>}
        </div>
      </div>
      {!s.suficiente ? (
        <div className="mb">
          <EstadoVacio titulo="Todavía no puedo probar con tu pasado" mensaje={s.texto_insuficiente} accion={puedeCargar ? { texto: "Subir mis ventas", href: "/datos" } : undefined} />
        </div>
      ) : (
        <>
          <section className="tarjeta mb" aria-labelledby="t-comparacion">
            <h2 id="t-comparacion">Lo que pasó y lo que habría pasado</h2>
            <Comparacion s={s} />
            {s.texto_sin_pedidos && <p className="sec">{s.texto_sin_pedidos}</p>}
            {avisoComparables(s.n_comparables_quiebre, s.n_evaluables, "los días sin stock") && (
              <p className="sec">{avisoComparables(s.n_comparables_quiebre, s.n_evaluables, "los días sin stock")}</p>
            )}
            {avisoComparables(s.n_comparables_inmovilizado, s.n_evaluables, "la plata inmovilizada") && (
              <p className="sec">{avisoComparables(s.n_comparables_inmovilizado, s.n_evaluables, "la plata inmovilizada")}</p>
            )}
          </section>
          {a?.ok && a.datos.disponible && <TarjetaAhorro a={a.datos} />}
          {s.destacados.length > 0 && (
            <section className="tarjeta mb" aria-labelledby="t-destacados">
              <h2 id="t-destacados">Los productos con más diferencia</h2>
              <Productos productos={s.destacados} />
            </section>
          )}
          {s.no_evaluables.length > 0 && (
            <section className="tarjeta mb" aria-labelledby="t-fuera">
              <h2 id="t-fuera">Lo que no pude probar</h2>
              <ul className="sin-margen">
                {s.no_evaluables.map((p) => <li key={`${p.producto_id}-${p.sucursal_id}`}><span className="cod">{p.codigo}</span> {p.descripcion ?? ""}: {p.texto_no_evaluable}</li>)}
              </ul>
            </section>
          )}
        </>
      )}
      <p className="sec">{s.nota}</p>
      <p className="sec sin-margen">{NOTA_APROBACION}</p>
    </>
  );
}
