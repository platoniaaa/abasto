import type { Metadata } from "next";
import Link from "next/link";

import { EstadoVacio } from "../../componentes/EstadoVacio";
import { type ColumnaTabla, Tabla } from "../../componentes/Tabla";
import { llamarApi } from "../../lib/api";
import { tomarAviso } from "../../lib/aviso_pagina";
import { CampoCodigo } from "../CampoCodigo";
import { restablecerSegundaClave } from "./acciones";
import { ALCANCE, ESTADO_EMPRESA, ESTADO_SOLICITUD, type EmpresaPanel, fecha, fechaHora, haceDias, plan } from "../../lib/plataforma";

export const metadata: Metadata = { title: "Empresas" };

type Filtros = { q?: string; plan_codigo?: string; estado?: string; con_solicitud_abierta?: string; sobre_limite?: string };

function Uso({ uso, limite }: { uso: number | null; limite: number | null }) {
  if (uso === null || limite === null) return <span className="sin-dato">Sin dato</span>;
  const sobre = uso > limite;
  return (
    <span className={sobre ? "uso sobre" : "uso"}>
      {uso.toLocaleString("es-CL")} <span className="de">de {limite.toLocaleString("es-CL")}</span>
      {sobre && <span className="oculto-visual"> (sobre el límite)</span>}
    </span>
  );
}

const NADA = <span className="sin-dato">Ninguna</span>;

/** Las columnas del panel: la empresa nombra la fila; en el celular cada empresa es una tarjeta con los mismos datos. */
const COLUMNAS: ColumnaTabla<EmpresaPanel>[] = [
  {
    clave: "empresa",
    titulo: "Empresa",
    celda: (e) => (
      <>
        <Link href={`/plataforma/empresas/${e.id}`}>{e.nombre_fantasia}</Link>
        <span className="sec">
          {e.rut ?? "Sin RUT"}
          {e.rut_repetido && <span className="chip amarillo peq-chip">RUT repetido</span>}
        </span>
      </>
    ),
    encabezadoFila: true,
  },
  {
    clave: "plan",
    titulo: "Plan",
    celda: (e) => <span className={e.plan_codigo === "pago" || e.plan_codigo === "una_sucursal" ? "chip verde" : "chip gris"}>{plan(e.plan_codigo)}</span>,
  },
  { clave: "estado", titulo: "Estado", celda: (e) => ESTADO_EMPRESA[e.estado] ?? e.estado },
  { clave: "alta", titulo: "Alta", celda: (e) => fecha(e.creado_en) },
  {
    clave: "actividad",
    titulo: "Última actividad",
    celda: (e) => (
      <>
        {fecha(e.ultima_actividad_en)}
        <span className="sec">{haceDias(e.ultima_actividad_en)}</span>
      </>
    ),
  },
  {
    clave: "sucursales",
    titulo: "Sucursales",
    celda: (e) => (
      <>
        <Uso uso={e.sucursales_activas} limite={e.limite_sucursales} />
        {e.tiene_bodega_central && <span className="sec">con bodega central</span>}
      </>
    ),
    numerica: true,
  },
  { clave: "usuarios", titulo: "Usuarios", celda: (e) => <Uso uso={e.usuarios} limite={e.limite_usuarios} />, numerica: true },
  { clave: "productos", titulo: "Productos", celda: (e) => <Uso uso={e.productos} limite={e.limite_productos} />, numerica: true },
  {
    clave: "calculo",
    titulo: "Último cálculo",
    celda: (e) => (e.ultima_corrida_fecha_datos ? `Datos al ${fecha(e.ultima_corrida_fecha_datos)}` : <span className="sin-dato">Sin cálculo</span>),
  },
  {
    clave: "solicitud",
    titulo: "Solicitud Pago",
    celda: (e) => (e.solicitud_plan_pago_estado ? <span className="chip neutro">{ESTADO_SOLICITUD[e.solicitud_plan_pago_estado]}</span> : NADA),
  },
  {
    clave: "alertas",
    titulo: "Alertas",
    celda: (e) => (e.alertas_abiertas > 0 ? <span className="chip amarillo">{e.alertas_abiertas}</span> : NADA),
    numerica: true,
  },
  {
    clave: "soporte",
    titulo: "Soporte",
    celda: (e) =>
      e.soporte_alcance ? (
        <>
          {ALCANCE[e.soporte_alcance]}
          <span className="sec">vence {fechaHora(e.soporte_vence_en)}</span>
        </>
      ) : (
        <span className="sin-dato">Sin soporte</span>
      ),
  },
];

/** 01 RF-ADM-002: todas las empresas con plan, estado, uso frente a límites, solicitud, alertas y soporte. */
export default async function Empresas({ searchParams }: { searchParams: Promise<Filtros> }) {
  const filtros = await searchParams;
  // Revisión #49: el aviso viene de la cookie que dejó Abasto, nunca de la dirección.
  const { error: aviso, ok: listo } = await tomarAviso("/plataforma");
  const q = new URLSearchParams();
  for (const clave of ["q", "plan_codigo", "estado", "con_solicitud_abierta", "sobre_limite"] as const) {
    const valor = filtros[clave];
    if (valor) q.set(clave, valor);
  }
  const r = await llamarApi<{ datos: EmpresaPanel[]; solicitudes_abiertas: number }>(`/api/v1/plataforma/empresas?${q.toString()}`);
  if (!r.ok) return <div className="aviso error" role="alert"><p>{r.error.mensaje}</p></div>;
  const empresas = r.datos.datos;
  const avisos = await llamarApi<{ transferencias_atrasadas: number }>("/api/v1/plataforma/avisos_contratacion");
  const atrasadas = avisos.ok ? avisos.datos.transferencias_atrasadas : 0;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Empresas</h1>
          <ul className="meta">
            <li>
              <strong>{empresas.length}</strong> {empresas.length === 1 ? "empresa" : "empresas"}
            </li>
            <li>
              <strong>{r.datos.solicitudes_abiertas}</strong> {r.datos.solicitudes_abiertas === 1 ? "solicitud de plan Pago abierta" : "solicitudes de plan Pago abiertas"}
            </li>
          </ul>
        </div>
        <div className="der">
          <Link className="btn sec2" href="/plataforma/solicitudes">
            Ver solicitudes
          </Link>
        </div>
      </div>
      {atrasadas > 0 && (
        <div className="aviso alerta" role="alert">
          <p>
            {atrasadas === 1 ? "Una transferencia pasó" : `${atrasadas} transferencias pasaron`} el plazo sin confirmar.{" "}
            <Link href="/plataforma/solicitudes">Revisar</Link>
          </p>
        </div>
      )}
      {aviso && (
        <div className="aviso error" role="alert">
          <p>{aviso}</p>
        </div>
      )}
      {listo && (
        <div className="aviso exito" role="status">
          <p>{listo}</p>
        </div>
      )}
      <form className="tarjeta mb" method="get" aria-label="Filtrar empresas">
        <div className="form-grid">
          <div className="campo">
            <label htmlFor="q">Buscar</label>
            <input id="q" name="q" type="search" placeholder="Nombre, razón social o RUT" defaultValue={filtros.q ?? ""} />
          </div>
          <div className="campo">
            <label htmlFor="plan_codigo">Plan</label>
            <select id="plan_codigo" name="plan_codigo" defaultValue={filtros.plan_codigo ?? ""}>
              <option value="">Todos</option>
              <option value="prueba">Prueba (antigua)</option>
              <option value="una_sucursal">1 sucursal</option>
              <option value="pago">Multisucursal</option>
              <option value="gratis">Gratis (anterior)</option>
            </select>
          </div>
          <div className="campo">
            <label htmlFor="estado">Estado</label>
            <select id="estado" name="estado" defaultValue={filtros.estado ?? ""}>
              <option value="">Todos</option>
              <option value="activa">Activa</option>
              <option value="suspendida">Suspendida</option>
              <option value="por_eliminar">Por eliminar</option>
            </select>
          </div>
          <div className="campo">
            <span className="lbl">Mostrar solo</span>
            <label className="check">
              <input type="checkbox" name="con_solicitud_abierta" value="true" defaultChecked={filtros.con_solicitud_abierta === "true"} /> Con solicitud abierta
            </label>
            <label className="check">
              <input type="checkbox" name="sobre_limite" value="true" defaultChecked={filtros.sobre_limite === "true"} /> Sobre algún límite
            </label>
          </div>
        </div>
        <div className="mt">
          <button className="btn peq" type="submit">
            Filtrar
          </button>
        </div>
      </form>
      {empresas.length === 0 ? (
        <EstadoVacio titulo="Ninguna empresa cumple estos filtros" mensaje="Prueba con otro nombre o quita los filtros." accion={{ texto: "Ver todas las empresas", href: "/plataforma" }} />
      ) : (
        <div className="tabla-empresas">
          <Tabla titulo="Empresas" columnas={COLUMNAS} filas={empresas} clave={(e) => e.id} vacio="Sin empresas." tarjetas />
        </div>
      )}
      {empresas[0]?.resumen_actualizado_en && <p className="sec mt">Resumen actualizado al {fechaHora(empresas[0].resumen_actualizado_en)}.</p>}
      <form className="tarjeta mt" action={restablecerSegundaClave} aria-labelledby="t-restablecer">
        <h2 id="t-restablecer">Restablecer la segunda clave de una persona</h2>
        <p className="sec">
          Solo si perdió el celular y sus códigos de respaldo, y verificaste su identidad fuera de Abasto (por ejemplo, en una
          videollamada). Se cierran sus sesiones y la configura de nuevo al entrar. Queda en la auditoría de plataforma.
        </p>
        <div className="form-grid">
          <div className="campo">
            <label htmlFor="rs-correo">Correo exacto de la cuenta</label>
            <input id="rs-correo" name="correo" type="email" required />
          </div>
          <div className="campo">
            <label htmlFor="rs-motivo">Cómo verificaste su identidad</label>
            <input id="rs-motivo" name="motivo" required minLength={10} maxLength={300} />
          </div>
          <CampoCodigo id="rs-codigo" ayuda="Tu propio código: restablecer la segunda clave de otra persona es una acción delicada." />
        </div>
        <div>
          <button className="btn peq" type="submit">
            Restablecer segunda clave
          </button>
        </div>
      </form>
    </>
  );
}
