import { redirect } from "next/navigation";

import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { clp, num } from "../../../lib/flujo";
import { IconoSemaforo } from "../IconoSemaforo";

type Sugerencia = {
  id: string;
  codigo: string;
  descripcion: string | null;
  sucursal: string;
  proveedor: string | null;
  stock_fisico: number | null;
  transito: number;
  punto_pedido: number;
  sugerido: number;
  costo_unitario_clp: number | null;
  es_riesgo_quiebre: boolean;
  exceso: number;
  motivo_texto: string;
  explicacion: string[];
  cantidad_ajustada: number | null;
  motivo_ajuste: string | null;
  cantidad_final: number;
};
type Salida = {
  corrida: { fecha_corte: string; dias_ventana: number; nivel_servicio: number; dias_cobertura: number } | null;
  sugerencias: Sugerencia[];
};

function conError(mensaje: string): never {
  redirect(`/sugerencias?error=${encodeURIComponent(mensaje)}`);
}

async function calcular(datos: FormData) {
  "use server";
  const r = await llamarApi("/api/v1/calculos", {
    metodo: "POST",
    cuerpo: {
      nivel_servicio: Number(datos.get("nivel_servicio")),
      dias_recientes: Number(datos.get("dias_recientes")),
      dias_cobertura: Number(datos.get("dias_cobertura")),
    },
  });
  if (!r.ok) conError(r.error.mensaje);
  redirect("/sugerencias");
}

async function ajustar(id: string, datos: FormData) {
  "use server";
  const r = await llamarApi(`/api/v1/sugerencias/${id}/ajuste`, {
    metodo: "POST",
    cuerpo: { cantidad: String(datos.get("cantidad")), motivo: String(datos.get("motivo")) },
  });
  if (!r.ok) conError(r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
  redirect("/sugerencias");
}

async function armar() {
  "use server";
  const r = await llamarApi("/api/v1/ordenes", { metodo: "POST" });
  if (!r.ok) conError(r.error.mensaje);
  redirect("/ordenes");
}

export default async function Sugerencias({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  const r = await llamarApi<Salida>("/api/v1/sugerencias");
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const { corrida, sugerencias } = r.datos;
  const total = sugerencias.reduce((suma, s) => suma + s.cantidad_final * (s.costo_unitario_clp ?? 0), 0);
  const enRiesgo = sugerencias.filter((s) => s.es_riesgo_quiebre).length;
  const conExceso = sugerencias.filter((s) => !s.es_riesgo_quiebre && s.exceso > 0).length;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Sugerencias de compra</h1>
          {corrida && <p className="sec">Ventas hasta {corrida.fecha_corte}, promedio de {corrida.dias_ventana} días.</p>}
        </div>
      </div>
      {error && <Aviso variante="error">{error}</Aviso>}
      {corrida && (
        <>
          <section className="tarjeta destacada">
            <div>
              <h2 className="etq">Total a comprar</h2>
              <p className="cifra">{clp(total)}</p>
              <p className="sec">Sin IVA</p>
            </div>
            <form action={armar}>
              <button className="boton boton--primario" type="submit">
                Armar órdenes de compra
              </button>
            </form>
          </section>
          <div className="grilla grilla--3">
            <div className="tarjeta luz luz--rojo">
              <IconoSemaforo color="rojo" />
              <div>
                <div className="luz__numero">{num(enRiesgo)}</div>
                <strong>En riesgo de quiebre</strong>
              </div>
            </div>
            <div className="tarjeta luz luz--ambar">
              <IconoSemaforo color="ambar" />
              <div>
                <div className="luz__numero">{num(conExceso)}</div>
                <strong>Con sobrestock</strong>
              </div>
            </div>
            <div className="tarjeta luz luz--verde">
              <IconoSemaforo color="verde" />
              <div>
                <div className="luz__numero">{num(sugerencias.length - enRiesgo - conExceso)}</div>
                <strong>En rango</strong>
              </div>
            </div>
          </div>
        </>
      )}
      <form action={calcular} className="tarjeta fila-acciones calculo">
        <label>
          Nivel de servicio
          <select name="nivel_servicio" defaultValue={String(corrida?.nivel_servicio ?? 0.95)}>
            {[0.85, 0.9, 0.95, 0.98, 0.99].map((n) => (
              <option key={n} value={n}>
                {Math.round(n * 100)}%
              </option>
            ))}
          </select>
        </label>
        <label>
          Días recientes
          <input type="number" name="dias_recientes" defaultValue={90} min={7} max={365} />
        </label>
        <label>
          Días de cobertura
          <input type="number" name="dias_cobertura" defaultValue={corrida?.dias_cobertura ?? 14} min={0} max={120} />
        </label>
        <button className="boton boton--primario" type="submit">
          Calcular
        </button>
      </form>
      {!corrida && <p>Aún no hay cálculo. Sube tus datos y presiona Calcular.</p>}
      {corrida && (
        <>
          <div className="tabla-cont" role="region" aria-label="Sugerencias" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th scope="col">Producto</th>
                  <th scope="col">Sucursal / Proveedor</th>
                  <th scope="col" className="num">Stock</th>
                  <th scope="col" className="num">Reorden</th>
                  <th scope="col" className="num">Cantidad</th>
                  <th scope="col">Motivo</th>
                  <th scope="col">Ajuste</th>
                </tr>
              </thead>
              <tbody>
                {sugerencias.map((s) => (
                  <tr key={s.id}>
                    <td className="prod">
                      <span className="cod">{s.codigo}</span>
                      {s.descripcion}
                    </td>
                    <td>
                      {s.sucursal}
                      <br />
                      {s.proveedor ?? "Sin proveedor"}
                    </td>
                    <td className="num">
                      {num(s.stock_fisico)}
                      {s.transito > 0 && <small>+{num(s.transito)} en tránsito</small>}
                    </td>
                    <td className="num">{num(s.punto_pedido, 1)}</td>
                    <td className="num">
                      <strong>{num(s.cantidad_final)}</strong>
                      {s.cantidad_ajustada !== null && <small>(motor: {num(s.sugerido)})</small>}
                    </td>
                    <td className="motivo">
                      {s.motivo_texto}{" "}
                      {s.es_riesgo_quiebre && <span className="sello sello--riesgo">Riesgo de quiebre</span>}
                      {s.exceso > 0 && <span className="sello sello--exceso">Sobrestock {num(s.exceso)} u</span>}
                      <details>
                        <summary>Paso a paso</summary>
                        <ol>
                          {s.explicacion.map((paso) => (
                            <li key={paso}>{paso}</li>
                          ))}
                        </ol>
                      </details>
                      {s.motivo_ajuste && <small>Ajuste: {s.motivo_ajuste}</small>}
                    </td>
                    <td>
                      <form action={ajustar.bind(null, s.id)} className="ajuste">
                        <input type="number" name="cantidad" min={0} step="any" required defaultValue={s.cantidad_final} aria-label={`Cantidad de ${s.codigo}`} />
                        <input type="text" name="motivo" required minLength={3} placeholder="Motivo" aria-label={`Motivo de ${s.codigo}`} />
                        <button className="boton boton--secundario boton--pequeno" type="submit">
                          Ajustar
                        </button>
                      </form>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
