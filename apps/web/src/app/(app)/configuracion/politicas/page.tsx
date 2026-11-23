import { randomUUID } from "node:crypto";

import Link from "next/link";
import { redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { llamarApi } from "../../../../lib/api";
import { puedo } from "../../../../lib/rol";

type Politica = {
  id: string;
  revision: number;
  alcance: string;
  sucursal: string | null;
  segmento_codigo: string | null;
  proveedor_codigo: string | null;
  proveedor: string | null;
  producto_codigo: string | null;
  producto: string | null;
  modo: string | null;
  csl_objetivo: number | null;
  piso: number | null;
  minimo_fijo: number | null;
  motivo: string;
  actualizado_por: string | null;
  actualizado_en: string;
};
type Sucursal = { id: string; nombre: string; activa: boolean };

const RUTA = "/configuracion/politicas";
const ALCANCES: Record<string, string> = { producto: "Producto", proveedor: "Proveedor", segmento: "Segmento", empresa: "Toda la empresa" };
const MODOS: Record<string, string> = {
  periodico: "Periódico",
  minimo_maximo: "Mínimo y máximo",
  minimo_fijo: "Mínimo fijo",
  contra_pedido: "Contra pedido",
  no_comprar: "No comprar",
};

function volver(error?: string, ok?: string, extra = ""): never {
  const q = error ? `?error=${encodeURIComponent(error)}` : ok ? `?ok=${encodeURIComponent(ok)}` : "";
  redirect(`${RUTA}${q}${extra}`);
}

const texto = (datos: FormData, n: string) => String(datos.get(n) ?? "").trim() || null;

async function crear(datos: FormData) {
  "use server";
  const alcance = String(datos.get("alcance") ?? "producto");
  const cuerpo = {
    alcance,
    sucursal_id: alcance === "producto" || alcance === "proveedor" ? texto(datos, "sucursal_id") : null,
    segmento_codigo: alcance === "segmento" ? texto(datos, "codigo") : null,
    proveedor_codigo: alcance === "proveedor" ? texto(datos, "codigo") : null,
    producto_codigo: alcance === "producto" ? texto(datos, "codigo") : null,
    modo: texto(datos, "modo"),
    // Tal como se escribieron: la API los lee a la chilena (1.000 es mil y 0,95 es 0,95), igual que en las planillas.
    csl_objetivo: texto(datos, "csl_objetivo"),
    piso: texto(datos, "piso"),
    minimo_fijo: texto(datos, "minimo_fijo"),
    motivo: texto(datos, "motivo") ?? "",
    confirmar_cobertura: datos.get("confirmar_cobertura") === "si",
  };
  const r = await llamarApi("/api/v1/politicas", { metodo: "POST", cuerpo, idempotencia: randomUUID() });
  if (!r.ok) volver(r.error.campos?.[0]?.mensaje ?? r.error.mensaje, undefined, r.error.codigo === "CONFIRMACION_REQUERIDA" ? "&cobertura=1" : "");
  volver(undefined, "Guardé la regla. Calcula de nuevo para ver su efecto en las sugerencias.");
}

async function borrar(id: string, revision: number) {
  "use server";
  const r = await llamarApi(`/api/v1/politicas/${id}/borrar`, { metodo: "POST", revision });
  if (!r.ok) volver(r.error.mensaje);
  volver(undefined, "Borré la regla.");
}

function valores(p: Politica): string {
  const partes = [
    p.modo ? MODOS[p.modo] ?? p.modo : null,
    p.csl_objetivo !== null ? `nivel de servicio ${(p.csl_objetivo * 100).toLocaleString("es-CL")}%` : null,
    p.piso !== null ? `piso ${p.piso.toLocaleString("es-CL")} u` : null,
    p.minimo_fijo !== null ? `mínimo fijo ${p.minimo_fijo.toLocaleString("es-CL")} u` : null,
  ];
  return partes.filter(Boolean).join(" · ");
}

function aQuien(p: Politica): string {
  if (p.alcance === "producto") return `${p.producto_codigo} ${p.producto ?? ""}`.trim();
  if (p.alcance === "proveedor") return `${p.proveedor_codigo} ${p.proveedor ?? ""}`.trim();
  if (p.alcance === "segmento") return p.segmento_codigo ?? "";
  return "Todos los productos";
}

/** Las reglas propias de la empresa para el motor (03 RF-MOT-076): gana la más específica, campo por campo. */
export default async function Politicas({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string; cobertura?: string }> }) {
  const { error, ok, cobertura } = await searchParams;
  const [ver, editar] = await Promise.all([puedo("motor.ver"), puedo("motor.editar")]);
  if (!ver) return <Aviso variante="info">Las reglas del cálculo las ven los Administradores y Compradores de tu empresa.</Aviso>;
  const [r, s] = await Promise.all([llamarApi<{ datos: Politica[] }>("/api/v1/politicas"), llamarApi<{ datos: Sucursal[] }>("/api/v1/sucursales")]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const sucursales = s.ok ? s.datos.datos.filter((x) => x.activa) : [];
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Reglas del cálculo</h1>
          <p className="sec sin-margen">
            Abasto recomienda cómo reponer cada producto. Aquí pones tus excepciones: para toda la empresa, un segmento, un proveedor o un producto (en una sucursal o en todas). Si hay varias, gana la más específica, campo por campo. Toda regla lleva su motivo.{" "}
            <Link href="/configuracion">Volver a Configuración</Link>
          </p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {!editar && <Aviso variante="info">Solo un Administrador puede crear, cambiar o borrar reglas.</Aviso>}
      <section className="tarjeta mb" aria-labelledby="t-reglas">
        <h2 id="t-reglas">Tus reglas</h2>
        {r.datos.datos.length === 0 ? (
          <p className="sec">Todavía no tienes reglas propias: todas las políticas vienen de la recomendación de Abasto.</p>
        ) : (
          <div className="tabla-cont" role="region" aria-label="Reglas del cálculo" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th scope="col">Alcance</th>
                  <th scope="col">Para</th>
                  <th scope="col">Sucursal</th>
                  <th scope="col">Regla</th>
                  <th scope="col">Motivo</th>
                  <th scope="col">Quién</th>
                  {editar && <th scope="col"><span className="oculto-visual">Acciones</span></th>}
                </tr>
              </thead>
              <tbody>
                {r.datos.datos.map((p) => (
                  <tr key={p.id}>
                    <td>{ALCANCES[p.alcance] ?? p.alcance}</td>
                    <td className="cod">{aQuien(p)}</td>
                    <td>{p.sucursal ?? "Todas"}</td>
                    <td>{valores(p)}</td>
                    <td>{p.motivo}</td>
                    <td className="sec">{p.actualizado_por ?? "—"}</td>
                    {editar && (
                      <td>
                        <form action={borrar.bind(null, p.id, p.revision)}>
                          <button className="btn sec2 peq" type="submit" aria-label={`Borrar la regla de ${aQuien(p)}`}>Borrar</button>
                        </form>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {editar && (
        <section className="tarjeta" aria-labelledby="t-nueva">
          <h2 id="t-nueva">Nueva regla</h2>
          <form action={crear}>
            <div className="form-grid">
              <div className="campo">
                <label htmlFor="alcance">Alcance</label>
                <select id="alcance" name="alcance" defaultValue="producto">
                  {Object.entries(ALCANCES).map(([v, t]) => <option key={v} value={v}>{t}</option>)}
                </select>
              </div>
              <div className="campo">
                <label htmlFor="codigo">Código</label>
                <input id="codigo" name="codigo" type="text" maxLength={80} placeholder="Producto, proveedor o segmento (FA_VA, CRITICO)" />
              </div>
              <div className="campo">
                <label htmlFor="sucursal_id">Sucursal</label>
                <select id="sucursal_id" name="sucursal_id" defaultValue="">
                  <option value="">Todas</option>
                  {sucursales.map((x) => <option key={x.id} value={x.id}>{x.nombre}</option>)}
                </select>
              </div>
              <div className="campo">
                <label htmlFor="modo">Modo</label>
                <select id="modo" name="modo" defaultValue="">
                  <option value="">El que recomiende Abasto</option>
                  {Object.entries(MODOS).map(([v, t]) => <option key={v} value={v}>{t}</option>)}
                </select>
              </div>
              <div className="campo"><label htmlFor="csl_objetivo">Nivel de servicio (0,50 a 0,995)</label><input id="csl_objetivo" name="csl_objetivo" type="text" inputMode="decimal" /></div>
              <div className="campo"><label htmlFor="piso">Piso (unidades)</label><input id="piso" name="piso" type="text" inputMode="decimal" /></div>
              <div className="campo"><label htmlFor="minimo_fijo">Mínimo fijo (unidades)</label><input id="minimo_fijo" name="minimo_fijo" type="text" inputMode="decimal" /></div>
              <div className="campo"><label htmlFor="motivo">Motivo</label><input id="motivo" name="motivo" type="text" required maxLength={300} /></div>
            </div>
            {cobertura && (
              <label className="check mt">
                <input type="checkbox" name="confirmar_cobertura" value="si" /> Entiendo que es mucha cobertura y la quiero igual
              </label>
            )}
            <button className="btn mt" type="submit">Guardar regla</button>
          </form>
        </section>
      )}
    </>
  );
}
