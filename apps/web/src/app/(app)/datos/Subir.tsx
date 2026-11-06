"use client";

import { useRouter } from "next/navigation";
import { type DragEvent, useState } from "react";

const TIPOS = ["proveedores", "productos", "ventas", "stock"] as const;
type Tipo = (typeof TIPOS)[number];
const NOMBRE: Record<Tipo, string> = { proveedores: "Proveedores", productos: "Productos", ventas: "Ventas", stock: "Stock" };

type Resultado = {
  archivo: string;
  tipo: Tipo | null;
  aceptada: boolean;
  filas_leidas?: number;
  filas_guardadas?: number;
  total_errores?: number;
  errores?: { fila: number; columna: string; mensaje: string }[];
  columnas_ignoradas?: string[];
  mensaje?: string;
};

const tipoDe = (nombre: string) => TIPOS.find((t) => nombre.toLowerCase().includes(t.replace(/s$/, ""))) ?? null;

export function Subir({ cargados }: { cargados: Record<Tipo, number> }) {
  const router = useRouter();
  const [resultados, setResultados] = useState<Resultado[]>([]);
  const [paso, setPaso] = useState<"inicio" | "revisando" | "resultado">("inicio");
  const [activa, setActiva] = useState(false);

  async function subir(lista: File[]) {
    setPaso("revisando");
    // Los proveedores van antes que los productos, y estos antes que ventas y stock.
    const orden = [...lista].sort((a, b) => TIPOS.indexOf(tipoDe(a.name) ?? "stock") - TIPOS.indexOf(tipoDe(b.name) ?? "stock"));
    const salida: Resultado[] = [];
    for (const archivo of orden) {
      const tipo = tipoDe(archivo.name);
      if (tipo === null) {
        salida.push({ archivo: archivo.name, tipo, aceptada: false, mensaje: "El nombre del archivo debe decir proveedores, productos, ventas o stock." });
        continue;
      }
      const r = await fetch(`/flujo/cargas/${tipo}`, { method: "POST", body: archivo });
      const datos = (await r.json().catch(() => null)) as (Partial<Resultado> & { error?: { mensaje?: string } }) | null;
      salida.push(r.ok && datos ? { ...datos, archivo: archivo.name, tipo, aceptada: Boolean(datos.aceptada) } : { archivo: archivo.name, tipo, aceptada: false, mensaje: datos?.error?.mensaje ?? "No pudimos subir este archivo." });
    }
    setResultados(salida);
    setPaso("resultado");
    router.refresh();
  }

  function soltar(e: DragEvent) {
    e.preventDefault();
    setActiva(false);
    if (e.dataTransfer.files.length) void subir([...e.dataTransfer.files]);
  }

  const indice = { inicio: 0, revisando: 1, resultado: 2 }[paso];
  return (
    <>
      <ol className="pasos" aria-label="Pasos de la carga">
        {["Subir", "Revisar fila por fila", "Resultado"].map((t, i) => (
          <li key={t} aria-current={i === indice ? "step" : undefined} className={i < indice ? "hecho" : undefined}>
            {i < indice ? "✓ " : `${i + 1}. `}{t}
          </li>
        ))}
      </ol>
      <section className="tarjeta mb" aria-labelledby="t-esperado">
        <h2 id="t-esperado">Lo que tienes cargado</h2>
        <ul className="lista-limpia">
          {TIPOS.map((t) => (
            <li className="fila-dato" key={t}>
              <span>{NOMBRE[t]} <a className="sec" href={`/flujo/archivo/cargas/plantillas/${t}`}>plantilla</a></span>
              {cargados[t] > 0 ? <span className="chip verde">{cargados[t].toLocaleString("es-CL")} filas</span> : <span className="chip gris">Pendiente</span>}
            </li>
          ))}
        </ul>
      </section>
      {paso === "revisando" && <section className="tarjeta" aria-busy="true"><h2>Revisando fila por fila</h2><p className="sin-margen">Estoy revisando tus archivos…</p></section>}
      {paso !== "revisando" && (
        <section className="tarjeta mb" aria-labelledby="t-subir">
          <h2 id="t-subir">Sube tus archivos</h2>
          <div
            className={activa ? "zona activa" : "zona"}
            onDragOver={(e) => { e.preventDefault(); setActiva(true); }}
            onDragLeave={() => setActiva(false)}
            onDrop={soltar}
          >
            <p><strong>Suelta aquí uno o varios archivos</strong></p>
            <p className="sec">Excel (.xlsx). El nombre debe decir proveedores, productos, ventas o stock.</p>
            <label className="btn" htmlFor="archivo">Elegir archivos</label>
            <input className="oculto-visual" id="archivo" type="file" multiple accept=".xlsx" onChange={(e) => { if (e.target.files?.length) void subir([...e.target.files]); e.target.value = ""; }} />
          </div>
        </section>
      )}
      {paso === "resultado" && resultados.map((r) => (
        <div key={r.archivo}>
          {r.aceptada ? (
            <div className="aviso exito" role="status"><p><strong>Aceptado.</strong> Usé {r.filas_guardadas?.toLocaleString("es-CL")} filas de «{r.archivo}».{r.columnas_ignoradas?.length ? ` No usé las columnas: ${r.columnas_ignoradas.join(", ")}.` : ""}</p></div>
          ) : (
            <div className="aviso error" role="alert">
              <div>
                <p><strong>Rechazado: «{r.archivo}».</strong> {r.mensaje ?? `Encontré ${r.total_errores} errores, así que no usé ninguna fila. Corrígelos y vuelve a subirlo.`}</p>
                {r.errores && <ul>{r.errores.slice(0, 10).map((e) => <li key={`${e.fila}-${e.columna}`}>Fila {e.fila} · {e.columna}: {e.mensaje}</li>)}</ul>}
              </div>
            </div>
          )}
        </div>
      ))}
    </>
  );
}
