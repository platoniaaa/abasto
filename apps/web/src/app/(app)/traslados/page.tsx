import type { Metadata } from "next";
import { randomUUID } from "node:crypto";

import Link from "next/link";
import { redirect } from "next/navigation";

import { Aviso } from "../../../componentes/Aviso";
import { EstadoVacio } from "../../../componentes/EstadoVacio";
import { llamarApi } from "../../../lib/api";
import { clp, num } from "../../../lib/flujo";
import { puedo } from "../../../lib/rol";
import { ChipTraslado } from "./estado";

export const metadata: Metadata = { title: "Traslados" };

type Sugerido = {
  id: string;
  codigo: string;
  descripcion: string | null;
  origen: string;
  destino: string;
  tipo: string;
  cantidad: number;
  valor_clp: number | null;
  motivo: string;
  explicacion: string[];
  en_traslado: number | null;
};
type Traslado = {
  id: string;
  numero: number;
  estado: string;
  estado_texto: string;
  tipo: string;
  origen: string;
  destino: string;
  lineas: number;
  valor_clp: number;
  fecha_envio: string | null;
  tiene_diferencia: boolean;
};
type Indicador = {
  clave: string;
  titulo: string;
  estado: "calculado" | "faltan_datos";
  valor: number | null;
  unidad: string | null;
  texto: string | null;
  motivo: string | null;
  como_se_calcula: string;
  detalle: Record<string, unknown>;
};

const MOTIVO: Record<string, string> = {
  TRASLADO_EXCESO_REACTIVO: "Se quedaría sin stock",
  TRASLADO_EXCESO_PROACTIVO: "Al origen le sobra",
};
const TIPO: Record<string, string> = { reparto_central: "Desde la bodega central", entre_sucursales: "Entre sucursales" };
const fechaCl = (iso: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("-") : "—");

async function armar() {
  "use server";
  const r = await llamarApi<{ traslados: string[] }>("/api/v1/traslados/desde_sugeridos", { metodo: "POST", idempotencia: randomUUID() });
  if (!r.ok) redirect(`/traslados?error=${encodeURIComponent(r.error.mensaje)}`);
  if (r.datos.traslados.length === 1) redirect(`/traslados/${r.datos.traslados[0]}`);
  redirect(`/traslados?ok=${encodeURIComponent("Armé los traslados: falta que un Administrador los apruebe.")}`);
}

function TarjetaIndicador({ i }: { i: Indicador }) {
  const cifra = i.valor === null ? "" : i.unidad === "CLP" ? clp(i.valor) : `${num(i.valor, 0)} u`;
  return (
    <article className="tarjeta" aria-labelledby={`ind-${i.clave}`} data-indicador={i.clave}>
      <div className="acciones-fila entre">
        <h3 id={`ind-${i.clave}`} className="sin-margen">{i.titulo}</h3>
        {i.estado === "faltan_datos" && <span className="chip gris">Faltan datos</span>}
        {i.detalle.estimado === true && <span className="chip neutro">Estimado</span>}
      </div>
      {i.estado === "calculado" ? (
        <>
          <div className="cifra">{cifra}</div>
          {i.texto && <p className="sec sin-margen">{i.texto}</p>}
        </>
      ) : (
        <p className="sec">{i.motivo}</p>
      )}
      <details className="ayuda">
        <summary>¿Cómo se calcula?</summary>
        <p>{i.como_se_calcula}</p>
      </details>
    </article>
  );
}

/** 04 RF-TRA-001, 007 y 009: lo sugerido (desde la bodega central y entre sucursales), los documentos y sus indicadores. */
export default async function Traslados({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [s, t, ind, puedeArmar] = await Promise.all([
    llamarApi<{ corrida_id: string | null; datos: Sugerido[] }>("/api/v1/traslados_sugeridos"),
    llamarApi<{ datos: Traslado[] }>("/api/v1/traslados"),
    llamarApi<{ datos: Indicador[] }>("/api/v1/traslados/indicadores"),
    puedo("traslados.editar"),
  ]);
  if (!s.ok) return <Aviso variante="error">{s.error.mensaje}</Aviso>;
  const sugeridos = s.datos.datos;
  const libres = sugeridos.filter((x) => x.en_traslado === null);
  const traslados = t.ok ? t.datos.datos : [];
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Traslados</h1>
          <p className="sec">Cuando a una sucursal le sobra y a otra le falta, primero se traslada y después se compra. Estas unidades ya están descontadas de la compra.</p>
        </div>
        {puedeArmar && libres.length > 0 && (
          <form action={armar} className="der">
            <button className="btn" type="submit">Armar traslados ({libres.length})</button>
          </form>
        )}
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}

      {ind.ok && (
        <section aria-label="Indicadores de traslados" className="grid g2 mb">
          {ind.datos.datos.map((i) => <TarjetaIndicador key={i.clave} i={i} />)}
        </section>
      )}

      <h2>Sugeridos por el último cálculo</h2>
      {s.datos.corrida_id === null && (
        <div className="mb">
          <EstadoVacio
            titulo="Todavía no hay un cálculo"
            mensaje="Calcula desde Sugerencias y aquí te digo qué conviene mover entre sucursales."
            accion={{ texto: "Ir a Sugerencias", href: "/sugerencias" }}
          />
        </div>
      )}
      {s.datos.corrida_id !== null && sugeridos.length === 0 && (
        <p className="tarjeta">Este cálculo no sugiere traslados: a ninguna sucursal le sobra lo que a otra le falta.</p>
      )}
      {sugeridos.length > 0 && (
        <div className="tabla-cont mb" role="region" aria-label="Traslados sugeridos" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th scope="col">Producto</th>
                <th scope="col">Desde</th>
                <th scope="col">Hacia</th>
                <th scope="col" className="num">Unidades</th>
                <th scope="col" className="num">Valor</th>
                <th scope="col">Por qué</th>
              </tr>
            </thead>
            <tbody>
              {sugeridos.map((x) => (
                <tr key={x.id}>
                  <td className="prod">
                    <strong>{x.codigo}</strong>
                    <div className="sec">{x.descripcion}</div>
                  </td>
                  <td>
                    {x.origen}
                    <div className="sec">{TIPO[x.tipo] ?? x.tipo}</div>
                  </td>
                  <td>{x.destino}</td>
                  <td className="num">{num(x.cantidad, 0)}</td>
                  <td className="num">{x.valor_clp === null ? <span className="sin-dato">Sin costo</span> : clp(x.valor_clp)}</td>
                  <td>
                    <span className="chip amarillo">{MOTIVO[x.motivo] ?? x.motivo}</span>
                    {x.en_traslado !== null && <span className="chip neutro">Ya en el traslado TR N° {x.en_traslado}</span>}
                    <div className="sec">{x.explicacion.join(" ")}</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <h2>Documentos de traslado</h2>
      {traslados.length === 0 ? (
        <EstadoVacio
          titulo="Todavía no hay traslados"
          mensaje="Ármalos desde lo sugerido: un Administrador los aprueba antes de que algo se mueva."
        />
      ) : (
        <div className="tabla-cont" role="region" aria-label="Documentos de traslado" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th scope="col">N°</th>
                <th scope="col">Desde</th>
                <th scope="col">Hacia</th>
                <th scope="col">Estado</th>
                <th scope="col" className="num">Líneas</th>
                <th scope="col" className="num">Valor</th>
                <th scope="col">Envío</th>
              </tr>
            </thead>
            <tbody>
              {traslados.map((x) => (
                <tr key={x.id}>
                  <td>
                    <Link href={`/traslados/${x.id}`}>TR N° {x.numero}</Link>
                  </td>
                  <td>{x.origen}</td>
                  <td>{x.destino}</td>
                  <td>
                    <ChipTraslado estado={x.estado} texto={x.estado_texto} />
                    {x.tiene_diferencia && <span className="chip amarillo">Con diferencia</span>}
                  </td>
                  <td className="num">{x.lineas}</td>
                  <td className="num">{clp(x.valor_clp)}</td>
                  <td>{fechaCl(x.fecha_envio)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
