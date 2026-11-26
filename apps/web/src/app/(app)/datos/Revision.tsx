"use client";

import { useState } from "react";

import { type Analisis, GRANULARIDAD, ORIGEN, type Opciones, avisoDeMeses, faltantes, repetidos } from "./carga";

type Props = {
  archivo: string;
  analisis: Analisis;
  opciones: Opciones;
  error: string | null;
  alCambiar: (o: Opciones) => void;
  alRevisar: (o: Opciones) => void;
  alConfirmar: (o: Opciones) => void;
  alDescartar: () => void;
};

/** La revisión antes de guardar (02 RF-DAT-041, 044 y 053): hoja, encabezados, mapeo, qué limpiamos, duplicados y vista previa. */
export function Revision({ archivo, analisis: a, opciones, error, alCambiar, alRevisar, alConfirmar, alDescartar }: Props) {
  const nombreCampo = Object.fromEntries(a.campos.map((c) => [c.nombre, c.encabezado]));
  const mapeoCambio = a.columnas.some((c) => (opciones.mapeo[String(c.posicion)] ?? null) !== c.campo);
  const fusionesActuales = new Set(opciones.fusiones.map((f) => f.destino));
  const fusionCambio = JSON.stringify(opciones.fusiones) !== JSON.stringify(a.opciones?.fusiones ?? []);
  const hojaCambio = opciones.hoja !== a.hoja || opciones.fila_encabezado !== a.fila_encabezado;
  const pendientes = faltantes(a.campos, opciones.mapeo, a.tipo);
  const dobles = repetidos(opciones.mapeo);
  const hayCambios = mapeoCambio || fusionCambio || hojaCambio;
  const [sucursalConfirmada, setSucursalConfirmada] = useState(false);
  const elegida = a.reemplazo?.opciones.find((o) => o.valor === opciones.reemplazar);
  // Las fechas van como aaaa-mm-dd: se comparan como texto. El límite lo pone la API.
  const fechaAntigua = Boolean(opciones.fecha_stock && a.fecha_stock?.minima && opciones.fecha_stock < a.fecha_stock.minima);
  const faltaDecidir =
    (Boolean(a.reemplazo) && !elegida) || (Boolean(a.aviso_sucursal) && !sucursalConfirmada) || (Boolean(a.fecha_stock) && (!opciones.fecha_stock || fechaAntigua));
  const puedeConfirmar = a.lista_para_confirmar && !hayCambios && !faltaDecidir && pendientes.length === 0 && dobles.length === 0;
  const meses = elegida ?? a;
  const avisoMeses = a.tipo === "ventas" ? avisoDeMeses(meses) : null;
  const mesesCortos = meses.aviso_meses === "sin_temporada" || meses.aviso_meses === "provisional" || meses.aviso_meses === "muy_corto";

  function elegir(posicion: number, campo: string) {
    alCambiar({ ...opciones, mapeo: { ...opciones.mapeo, [String(posicion)]: campo || null } });
  }

  function fusionar(variantes: string[], destino: string, si: boolean) {
    const resto = opciones.fusiones.filter((f) => f.destino !== destino);
    alCambiar({ ...opciones, fusiones: si ? [...resto, { variantes, destino }] : resto });
  }

  return (
    <section className="tarjeta mb" aria-labelledby="t-revision">
      <h2 id="t-revision">Revisa cómo leí «{archivo}»</h2>
      <p className="sec">Nada se guarda hasta que confirmes. {a.granularidad ? `Lo leo como ${GRANULARIDAD[a.granularidad]}.` : ""}</p>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}

      <div className="form-grid">
        {a.hojas.length > 1 && (
          <div className="campo">
            <label htmlFor="hoja">Hoja</label>
            <select id="hoja" value={opciones.hoja ?? a.hoja} onChange={(e) => alCambiar({ ...opciones, hoja: e.target.value, fila_encabezado: undefined, mapeo: {} })}>
              {a.hojas.map((h) => <option key={h.nombre} value={h.nombre}>{h.nombre} ({h.filas.toLocaleString("es-CL")} filas)</option>)}
            </select>
          </div>
        )}
        <div className="campo">
          <label htmlFor="fila-encabezado">Fila de los títulos</label>
          <input id="fila-encabezado" type="number" min={1} value={opciones.fila_encabezado ?? a.fila_encabezado} onChange={(e) => alCambiar({ ...opciones, fila_encabezado: Number(e.target.value) || undefined, mapeo: {} })} />
        </div>
      </div>

      <h3>Columnas</h3>
      <div className="tabla-cont" role="region" aria-label="Columnas del archivo" tabIndex={0}>
        <table>
          <thead><tr><th scope="col">Columna del archivo</th><th scope="col">Es</th><th scope="col">Cómo la reconocí</th></tr></thead>
          <tbody>
            {a.columnas.map((c) => {
              const valor = opciones.mapeo[String(c.posicion)] ?? "";
              return (
                <tr key={c.posicion}>
                  <td>{c.encabezado}</td>
                  <td>
                    <label className="oculto-visual" htmlFor={`col-${c.posicion}`}>Campo de {c.encabezado}</label>
                    <select id={`col-${c.posicion}`} value={valor} onChange={(e) => elegir(c.posicion, e.target.value)}>
                      <option value="">No usar esta columna</option>
                      {a.campos.map((campo) => <option key={campo.nombre} value={campo.nombre}>{campo.encabezado}{campo.obligatorio ? " *" : ""}</option>)}
                    </select>
                  </td>
                  <td>
                    {ORIGEN[c.origen]}
                    {c.origen === "similitud" && c.propuesto && valor !== c.propuesto && (
                      <> · se parece a {nombreCampo[c.propuesto]} ({Math.round((c.similitud ?? 0) * 100)}%){" "}
                        <button type="button" className="btn sec" onClick={() => elegir(c.posicion, c.propuesto ?? "")}>Usar {nombreCampo[c.propuesto]}</button>
                      </>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {pendientes.length > 0 && <p className="error-campo" role="status">Falta elegir la columna de: {pendientes.join(", ")}.</p>}
      {dobles.length > 0 && <p className="error-campo" role="status">Elegiste {dobles.map((d) => nombreCampo[d]).join(", ")} para dos columnas; deja solo una.</p>}

      {a.resumen.length > 0 && (
        <>
          <h3>Qué limpiamos</h3>
          <ul aria-label="Qué limpiamos">{a.resumen.map((frase) => <li key={frase}>{frase}</li>)}</ul>
        </>
      )}

      {a.duplicados.length > 0 && (
        <>
          <h3>Códigos que parecen el mismo</h3>
          <p className="sec">No los junto solo: marca los que quieras fusionar.</p>
          <ul className="lista-limpia">
            {a.duplicados.map((d) => (
              <li key={d.clave} className="check">
                <input id={`dup-${d.clave}`} type="checkbox" checked={fusionesActuales.has(d.propuesto)} onChange={(e) => fusionar(d.variantes, d.propuesto, e.target.checked)} />
                <label htmlFor={`dup-${d.clave}`}>Fusionar {d.variantes.map((v) => `«${v}»`).join(", ")} en «{d.propuesto}»{d.existente ? " (ya está en Abasto)" : ""}</label>
              </li>
            ))}
          </ul>
        </>
      )}

      {a.errores.length > 0 && (
        <div className="aviso error" role="alert">
          <div>
            <p><strong>{a.total_errores.toLocaleString("es-CL")} problemas.</strong> Con errores no guardo ninguna fila.</p>
            <ul>{a.errores.slice(0, 10).map((e) => <li key={`${e.fila}-${e.columna}-${e.mensaje}`}>{e.fila > 0 ? `Fila ${e.fila}: ` : ""}{e.mensaje}</li>)}</ul>
          </div>
        </div>
      )}

      {a.vista_previa.length > 0 && (
        <>
          <h3>Así quedan las primeras filas</h3>
          <div className="tabla-cont" role="region" aria-label="Vista previa" tabIndex={0}>
            <table>
              <thead><tr><th scope="col">Fila</th>{Object.keys(a.vista_previa[0].valores).map((k) => <th scope="col" key={k}>{nombreCampo[k] ?? k}</th>)}</tr></thead>
              <tbody>
                {a.vista_previa.map((f) => <tr key={f.fila}><td>{f.fila}</td>{Object.entries(f.valores).map(([k, v]) => <td key={k}>{v}</td>)}</tr>)}
              </tbody>
            </table>
          </div>
        </>
      )}
      {avisoMeses && (
        <div className={`aviso ${mesesCortos ? "alerta" : "info"} mt`} role="status" aria-label="Meses de ventas">
          <p>{avisoMeses}</p>
        </div>
      )}
      {a.fecha_stock && (
        <div className="campo mt">
          <label htmlFor="fecha-stock">{a.fecha_stock.pregunta}</label>
          <input id="fecha-stock" type="date" required min={a.fecha_stock.minima} max={a.fecha_stock.maxima} value={opciones.fecha_stock ?? ""} onChange={(e) => alCambiar({ ...opciones, fecha_stock: e.target.value || undefined })} />
          {fechaAntigua && <p className="error-campo" role="status">{a.fecha_stock.aviso_minima}</p>}
        </div>
      )}
      {a.aviso_sucursal && (
        <div className="aviso alerta mt">
          <label className="check">
            <input type="checkbox" checked={sucursalConfirmada} onChange={(e) => setSucursalConfirmada(e.target.checked)} />
            <span>{a.aviso_sucursal}</span>
          </label>
        </div>
      )}
      {a.reemplazo && (
        <div className="aviso alerta mt">
          <div role="radiogroup" aria-labelledby="t-reemplazo">
            <div id="t-reemplazo">{a.reemplazo.sucursales.map((s) => <p key={s.sucursal_id}>{s.texto}</p>)}</div>
            {a.reemplazo.opciones.map((o) => (
              <label className="check" key={o.valor}>
                <input type="radio" name="reemplazar" value={o.valor} checked={opciones.reemplazar === o.valor} onChange={() => alCambiar({ ...opciones, reemplazar: o.valor })} />
                <span>{o.texto}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      <div className="mt">
        {hayCambios || !a.lista_para_confirmar ? (
          <button className="btn" type="button" disabled={dobles.length > 0} onClick={() => alRevisar(opciones)}>Revisar con estos cambios</button>
        ) : null}{" "}
        <button className="btn" type="button" disabled={!puedeConfirmar} onClick={() => alConfirmar(opciones)}>Confirmar y guardar</button>{" "}
        <button className="btn sec" type="button" onClick={alDescartar}>Descartar</button>
      </div>
    </section>
  );
}
