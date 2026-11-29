import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { EstadoVacio } from "../../../componentes/EstadoVacio";
import { type ColumnaTabla, Tabla } from "../../../componentes/Tabla";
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

const CANALES: Record<CanalPedido, string> = {
  correo: "Correo",
  whatsapp: "WhatsApp",
  portal: "Portal B2B",
};

export const metadata: Metadata = { title: "Proveedores" };

/** La ficha completa o lo que le falta, como insignia: así se ve de un vistazo a quién hay que completar. */
function Ficha({ faltantes }: { faltantes: number | null }) {
  if (faltantes === null) return <span className="sin-dato">Sin revisar</span>;
  return (
    <span className={`chip ${faltantes === 0 ? "verde" : "amarillo"}`}>
      {textoFaltantes(faltantes)}
    </span>
  );
}

function columnas(editar: boolean): ColumnaTabla<Proveedor>[] {
  return [
    {
      clave: "proveedor",
      titulo: "Proveedor",
      celda: (p) => (
        <>
          <Link href={`/proveedores/${p.id}`}>{p.nombre}</Link>
          <span className="sec cod">{p.codigo}</span>
        </>
      ),
      encabezadoFila: true,
    },
    {
      clave: "ficha",
      titulo: "Ficha",
      celda: (p) => <Ficha faltantes={p.n_faltantes} />,
    },
    {
      clave: "plazo",
      titulo: "Plazo de entrega",
      celda: (p) => (p.plazo_dias === 1 ? "1 día" : `${p.plazo_dias} días`),
      numerica: true,
    },
    {
      clave: "canal",
      titulo: "Le pides por",
      celda: (p) => CANALES[p.canal_pedido],
    },
    {
      clave: "costo",
      titulo: "Costo de pedir",
      celda: (p) =>
        p.costo_pedir_clp === null ? (
          <span className="sin-dato">Sin dato</span>
        ) : (
          clp(p.costo_pedir_clp)
        ),
      numerica: true,
    },
    {
      clave: "accion",
      titulo: "Acciones",
      celda: (p) => (
        <span className="celda-accion">
          <Link
            className="btn sec2 peq"
            href={`/proveedores/${p.id}`}
            aria-label={`Ver ficha de ${p.nombre}`}
          >
            Ver ficha
          </Link>
          {editar && p.en_plan && (p.n_faltantes ?? 0) > 0 && (
            <CompletarConAbastin id={p.id} nombre={p.nombre} />
          )}
        </span>
      ),
    },
  ];
}

/** Los proveedores con lo que le falta a su ficha (confianza T3). Cada uno se completa en su ficha o con ayuda de Abastín. */
export default async function Proveedores({
  searchParams,
}: {
  searchParams: Promise<{ error?: string; ok?: string }>;
}) {
  const { error, ok } = await searchParams;
  const [r, editar] = await Promise.all([
    llamarApi<Proveedor[]>("/api/v1/proveedores"),
    puedo("proveedores.editar"),
  ]);
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const fuera = r.datos.filter((p) => !p.en_plan).length;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Proveedores</h1>
          <p className="sec sin-margen">
            A quién le compras, en cuántos días te entrega y por dónde le pides.
            Con la ficha completa Abasto te dice cada cuánto conviene pedirle;
            Abastín te ayuda a llenarla y tú confirmas.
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
      {error && (
        <div className="aviso error" role="alert">
          <p>{error}</p>
        </div>
      )}
      {ok && (
        <div className="aviso exito" role="status">
          <p>{ok}</p>
        </div>
      )}
      {fuera > 0 && (
        <Aviso variante="info">
          Tu plan gratis optimiza 10 proveedores. Los demás se guardan y siguen
          en tus sugerencias.
        </Aviso>
      )}
      {r.datos.length === 0 && (
        <EstadoVacio
          titulo="Todavía no tienes proveedores"
          mensaje="Súbelos con la planilla de proveedores en Cargas o créalos uno por uno. Con su plazo y su mínimo te digo cuándo pedirle a cada uno."
          accion={
            editar
              ? { texto: "Subir mis proveedores", href: "/datos" }
              : undefined
          }
        />
      )}
      {r.datos.length > 0 && (
        <Tabla
          titulo="Tus proveedores"
          columnas={columnas(editar)}
          filas={r.datos}
          clave={(p) => p.id}
          vacio="Sin proveedores."
          tarjetas
        />
      )}
    </>
  );
}
