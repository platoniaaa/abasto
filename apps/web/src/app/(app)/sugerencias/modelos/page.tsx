import Link from "next/link";

import { llamarApi } from "../../../../lib/api";
import { TablaModelos, type VistaModelos } from "./TablaModelos";

const MAXIMO = 300;

/** «Cambiar modelo a estos {n}» desde Sugerencias (confianza T4): la vista previa sumada de los productos elegidos. */
export default async function CambiarModelos({
  searchParams,
}: {
  searchParams: Promise<{ p?: string | string[]; error?: string; confirmar?: string }>;
}) {
  const { p, error, confirmar } = await searchParams;
  const ids = [...new Set((Array.isArray(p) ? p : p ? [p] : []).filter(Boolean))].slice(0, MAXIMO);
  const volver = <p className="sin-margen"><Link href="/sugerencias">← Volver a Sugerencias</Link></p>;
  if (ids.length === 0) return <>{volver}<p>Elige productos en Sugerencias para cambiarles el modelo.</p></>;
  const r = await llamarApi<VistaModelos>("/api/v1/modelos/vista_previa", { metodo: "POST", cuerpo: { alcance: "producto", producto_ids: ids } });
  const tabla = `/sugerencias/modelos?${ids.map((id) => `p=${encodeURIComponent(id)}`).join("&")}`;
  return (
    <>
      {volver}
      <div className="encabezado">
        <div>
          <h1>Cambiar modelo a estos {ids.length}</h1>
          <p className="sec sin-margen">Abasto elige el modelo de cada producto. Si lo cambias, queda registrado que lo decidiste tú.</p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {r.ok ? (
        <section className="tarjeta" aria-labelledby="t-modelos">
          <h2 id="t-modelos">Qué pasaría con cada modelo</h2>
          <TablaModelos vista={r.datos} productoIds={ids} destino="/sugerencias" tabla={tabla} confirmar={confirmar === "1"} />
        </section>
      ) : (
        <div className="aviso error" role="alert"><p>{r.error.mensaje}</p></div>
      )}
    </>
  );
}
