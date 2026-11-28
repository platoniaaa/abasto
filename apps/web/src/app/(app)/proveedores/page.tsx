import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { puedo } from "../../../lib/rol";
import { clp } from "../../../lib/flujo";
import type { CanalPedido } from "../abastin/tipos";
import { CompletarConAbastin } from "./CompletarConAbastin";
import { textoFaltantes } from "./ficha";

type Proveedor = {
  id: string;
  codigo: string;
  nombre: string;
  plazo_dias: number;
  correo_pedidos: string | null;
  canal_pedido: CanalPedido;
  whatsapp_pedidos: string | null;
  portal_url: string | null;
  portal_disponible: boolean;
  completo_pct: number | null;
  n_faltantes: number | null;
  costo_pedir_clp: number | null;
  en_plan: boolean;
};

const CANALES: Record<CanalPedido, string> = { correo: "Correo", whatsapp: "WhatsApp", portal: "Portal B2B" };

/** Los proveedores con lo que le falta a su ficha (confianza T3). Cada uno se completa en su ficha o con ayuda de Abastín. */
export default async function Proveedores({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [r, editar] = await Promise.all([llamarApi<Proveedor[]>("/api/v1/proveedores"), puedo("proveedores.editar")]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const fuera = r.datos.filter((p) => !p.en_plan).length;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Proveedores</h1>
          <p className="sec sin-margen">
            La ficha de cada proveedor: plazo, días de pedido, monto mínimo, por dónde le pides y cuánto te cuesta cada pedido. Con esos datos Abasto calcula mejor y te dice cada cuánto conviene pedirle. Abastín te ayuda a completarlos: te pregunta y tú confirmas antes de que se guarde.
          </p>
        </div>
        {editar && (
          <div className="der">
            <Link className="btn" href="/proveedores/nuevo">
              Nuevo proveedor
            </Link>
          </div>
        )}
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      {fuera > 0 && <Aviso variante="info">Tu plan gratis optimiza 10 proveedores. Los demás se guardan y siguen en tus sugerencias.</Aviso>}
      {r.datos.length === 0 && <Aviso variante="info">Todavía no tienes proveedores. Créalos con «Nuevo proveedor» o súbelos en Cargas con la planilla de proveedores.</Aviso>}
      {r.datos.length > 0 && (
        <div className="tabla-cont" role="region" aria-label="Proveedores" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th scope="col">Proveedor</th>
                <th scope="col">Ficha</th>
                <th scope="col" className="num">Plazo (días)</th>
                <th scope="col">Canal de pedido</th>
                <th scope="col" className="num">Costo de pedir</th>
                <th scope="col"><span className="oculto-visual">Acciones</span></th>
              </tr>
            </thead>
            <tbody>
              {r.datos.map((p) => (
                <tr key={p.id}>
                  <td>
                    <Link href={`/proveedores/${p.id}`}>{p.nombre}</Link>
                    <div className="sec cod">{p.codigo}</div>
                  </td>
                  <td>{p.n_faltantes === null ? "—" : textoFaltantes(p.n_faltantes)}</td>
                  <td className="num">{p.plazo_dias}</td>
                  <td>{CANALES[p.canal_pedido]}</td>
                  <td className="num">{p.costo_pedir_clp === null ? "Sin dato" : clp(p.costo_pedir_clp)}</td>
                  <td>
                    <div className="acciones-fila">
                      <Link className="btn sec2 peq" href={`/proveedores/${p.id}`}>Ver ficha</Link>
                      {editar && p.en_plan && (p.n_faltantes ?? 0) > 0 && <CompletarConAbastin id={p.id} nombre={p.nombre} />}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
