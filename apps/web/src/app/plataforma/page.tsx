import Link from "next/link";

import { llamarApi } from "../../lib/api";
import { CampoCodigo } from "../CampoCodigo";
import { restablecerSegundaClave } from "./acciones";
import { ALCANCE, ESTADO_EMPRESA, ESTADO_SOLICITUD, type EmpresaPanel, estadoPrueba, fecha, fechaHora, haceDias, plan } from "../../lib/plataforma";

type Filtros = { q?: string; plan_codigo?: string; estado?: string; con_solicitud_abierta?: string; sobre_limite?: string; error?: string };

function Uso({ uso, limite }: { uso: number | null; limite: number | null }) {
  if (uso === null || limite === null) return <span className="sec">—</span>;
  const sobre = uso > limite;
  return (
    <span className={sobre ? "uso sobre" : "uso"}>
      {uso.toLocaleString("es-CL")} <span className="de">de {limite.toLocaleString("es-CL")}</span>
      {sobre && <span className="oculto-visual"> (sobre el límite)</span>}
    </span>
  );
}

/** 01 RF-ADM-002: todas las empresas con plan, estado, uso frente a límites, solicitud, alertas y soporte. */
export default async function Empresas({ searchParams }: { searchParams: Promise<Filtros> }) {
  const filtros = await searchParams;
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
          <p className="sec sin-margen">
            {empresas.length} empresas · {r.datos.solicitudes_abiertas} solicitudes de plan Pago abiertas ·{" "}
            <Link href="/plataforma/solicitudes">ver solicitudes</Link>
          </p>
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
      {filtros.error && (
        <div className="aviso error" role="alert">
          <p>{filtros.error}</p>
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
              <option value="prueba">Prueba</option>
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
      <div className="tabla-cont" role="region" aria-label="Empresas" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Empresa</th>
              <th scope="col">Plan</th>
              <th scope="col">Estado</th>
              <th scope="col">Alta</th>
              <th scope="col">Última actividad</th>
              <th scope="col" className="num">Sucursales</th>
              <th scope="col" className="num">Usuarios</th>
              <th scope="col" className="num">Productos</th>
              <th scope="col">Último cálculo</th>
              <th scope="col">Solicitud Pago</th>
              <th scope="col" className="num">Alertas</th>
              <th scope="col">Soporte</th>
            </tr>
          </thead>
          <tbody>
            {empresas.map((e) => (
              <tr key={e.id}>
                <td>
                  <Link href={`/plataforma/empresas/${e.id}`}>{e.nombre_fantasia}</Link>
                  <div className="sec">
                    {e.rut ?? "Sin RUT"}
                    {e.rut_repetido && <span className="chip amarillo"> RUT repetido</span>}
                  </div>
                </td>
                <td>
                  <span className={e.plan_codigo === "pago" || e.plan_codigo === "una_sucursal" ? "chip verde" : "chip gris"}>{plan(e.plan_codigo)}</span>
                  {estadoPrueba(e.prueba_vence_en) && (
                    <div className={estadoPrueba(e.prueba_vence_en)?.vencida ? "sec texto-alerta" : "sec"}>{estadoPrueba(e.prueba_vence_en)?.texto}</div>
                  )}
                </td>
                <td>{ESTADO_EMPRESA[e.estado] ?? e.estado}</td>
                <td>{fecha(e.creado_en)}</td>
                <td>
                  {fecha(e.ultima_actividad_en)}
                  <div className="sec">{haceDias(e.ultima_actividad_en)}</div>
                </td>
                <td className="num">
                  <Uso uso={e.sucursales_activas} limite={e.limite_sucursales} />
                  {e.tiene_bodega_central && <div className="sec">con bodega central</div>}
                </td>
                <td className="num">
                  <Uso uso={e.usuarios} limite={e.limite_usuarios} />
                </td>
                <td className="num">
                  <Uso uso={e.productos} limite={e.limite_productos} />
                </td>
                <td>{e.ultima_corrida_fecha_datos ? `Datos al ${fecha(e.ultima_corrida_fecha_datos)}` : <span className="sec">Sin cálculo</span>}</td>
                <td>{e.solicitud_plan_pago_estado ? <span className="chip neutro">{ESTADO_SOLICITUD[e.solicitud_plan_pago_estado]}</span> : "—"}</td>
                <td className="num">{e.alertas_abiertas}</td>
                <td>
                  {e.soporte_alcance ? (
                    <>
                      {ALCANCE[e.soporte_alcance]}
                      <div className="sec">vence {fechaHora(e.soporte_vence_en)}</div>
                    </>
                  ) : (
                    "—"
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {empresas[0]?.resumen_actualizado_en && <p className="sec mt">Resumen actualizado al {fechaHora(empresas[0].resumen_actualizado_en)}.</p>}
      <form className="tarjeta mt form-grid" action={restablecerSegundaClave} aria-labelledby="t-restablecer">
        <h2 id="t-restablecer">Restablecer la segunda clave de una persona</h2>
        <p className="sec">
          Solo si perdió el celular y sus códigos de respaldo, y verificaste su identidad fuera de Abasto (por ejemplo, en una
          videollamada). Se cierran sus sesiones y la configura de nuevo al entrar. Queda en la auditoría de plataforma.
        </p>
        <div className="campo">
          <label htmlFor="rs-correo">Correo exacto de la cuenta</label>
          <input id="rs-correo" name="correo" type="email" required />
        </div>
        <div className="campo">
          <label htmlFor="rs-motivo">Cómo verificaste su identidad</label>
          <input id="rs-motivo" name="motivo" required minLength={10} maxLength={300} />
        </div>
        <CampoCodigo id="rs-codigo" ayuda="Tu propio código: restablecer la segunda clave de otra persona es una acción delicada." />
        <div>
          <button className="btn peq" type="submit">
            Restablecer segunda clave
          </button>
        </div>
      </form>
    </>
  );
}
