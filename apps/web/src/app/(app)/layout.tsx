import "../maqueta.css";
import "../plataforma.css";

import { cookies } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { COOKIE_ACCESO_SOPORTE, llamarApi } from "../../lib/api";
import { debeActivarSegundaClave, RUTA_SEGUNDA_CLAVE } from "../../lib/auth/segunda_clave";
import { sesionActual } from "../../lib/auth/sesion";
import { MAXIMO_CONTADOR } from "../../lib/avisos";
import { RUTA_ACEPTAR_TERMINOS, type SesionApi } from "../../lib/entrada";
import { type Actor, puede } from "../../lib/permisos";
import { type Enlace, MarcoFlujo, TRAZO_PLAN, TRAZO_TRASLADOS } from "./MarcoFlujo";
import type { Uso } from "./PanelAbastin";
import { diasRestantes, NOMBRE_PLAN, PLANES, type Precios, textoPrecio } from "../../lib/planes";
import { salirDeSoporte } from "./soporte";

const ROLES: Record<string, string> = { administrador: "Administrador", comprador: "Comprador", encargado_sucursal: "Encargado de sucursal" };
type SesionSoporte = { empresa_id: string; nombre_fantasia: string; alcance: string; vence_en: string; plan_codigo: string };
type EmpresaConFunciones = NonNullable<SesionApi["empresa_activa"]> & { funciones?: Record<string, boolean> };

const fecha = (iso: string) =>
  new Date(iso).toLocaleString("es-CL", { timeZone: "America/Santiago", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });

/** El super-admin solo entra aquí en modo soporte, con la franja fija de 01 RF-ADM-041.CA2. */
async function marcoDeSoporte(children: ReactNode, nombre: string) {
  const s = await llamarApi<SesionSoporte>("/api/v1/soporte/sesion");
  if (!s.ok) redirect(`/plataforma/soporte-terminado?mensaje=${encodeURIComponent(s.error.mensaje)}`);
  const d = s.datos;
  const alcance = d.alcance === "lectura" ? "Solo ver" : "Ver y cambiar";
  const extras: Enlace[] = d.plan_codigo === "pago" ? [{ ruta: "/traslados", texto: "Traslados", trazo: TRAZO_TRASLADOS }] : [];
  const franja = (
    <div className="franja-soporte" role="status">
      <span>
        <strong>Modo soporte en {d.nombre_fantasia}</strong> · {alcance} · vence el {fecha(d.vence_en)}
      </span>
      <form action={salirDeSoporte.bind(null, d.empresa_id)}>
        <button className="btn sec2 peq" type="submit">
          Salir
        </button>
      </form>
    </div>
  );
  return (
    <MarcoFlujo empresa={d.nombre_fantasia} detalle={`${nombre} · Equipo de Abasto · ${alcance}`} avisoAbastin={null} extras={extras} soporte={franja}>
      {children}
    </MarcoFlujo>
  );
}

/** Decisión del fundador del 17-11-2026: cuántos días quedan de prueba y, al vencer, que hay que elegir plan (solo lectura). */
function AvisoPrueba({ venceEn, vencida, esAdmin, precios }: { venceEn: string | null; vencida: boolean; esAdmin: boolean; precios: Precios | null }) {
  if (!venceEn) return null;
  const elegir = esAdmin ? (
    <Link href="/plan" className="btn peq">
      Elegir plan
    </Link>
  ) : (
    <span>Pídele a un Administrador de tu empresa que elija el plan.</span>
  );
  if (vencida) {
    return (
      <div className="aviso alerta franja-prueba" role="alert">
        <p>
          <strong>Tu prueba terminó.</strong> Tus datos siguen aquí y puedes verlos, pero para seguir cargando y comprando hay que elegir un plan.
        </p>
        <p className="sin-margen">
          {PLANES.map((x) => `${x.nombre}: ${textoPrecio(precios, x.codigo).precio}`).join(" · ")}
        </p>
        {elegir}
      </div>
    );
  }
  const dias = diasRestantes(venceEn);
  return (
    <div className="aviso info franja-prueba" role="status">
      <p>
        <strong>
          Te {dias === 1 ? "queda 1 día" : `quedan ${dias} días`} de prueba
        </strong>{" "}
        (hasta el {fecha(venceEn)}). Tienes todo Abasto mientras tanto.
      </p>
      {esAdmin && (
        <Link href="/plan" className="btn sec2 peq">
          Ver planes
        </Link>
      )}
    </div>
  );
}

export default async function LayoutFlujo({ children }: { children: ReactNode }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (sesion.esSuperAdmin) {
    if (debeActivarSegundaClave(sesion)) redirect(`${RUTA_SEGUNDA_CLAVE}?motivo=plataforma`);
    if (!(await cookies()).get(COOKIE_ACCESO_SOPORTE)?.value) redirect("/plataforma");
    return marcoDeSoporte(children, sesion.nombre);
  }
  if (!sesion.empresaActivaId) redirect("/crear-empresa");
  const datos = await llamarApi<SesionApi>("/api/v1/sesion");
  // 01 RF-PLAT-082.CA1: por eliminar, la única pantalla es la de cancelación (con la descarga de los datos). Antes que los términos:
  // el plazo corre y cancelar no exige aceptar una versión nueva (07 RF-API-002.CA5).
  if (datos.ok && datos.datos.empresa_activa?.estado === "por_eliminar") redirect("/empresa-por-eliminar");
  if (datos.ok && datos.datos.terminos_pendientes) redirect(RUTA_ACEPTAR_TERMINOS); // 01 RF-PLAT-007.CA3
  if (!datos.ok || !datos.datos.empresa_activa) redirect("/entrar?error=sesion");
  const empresa: EmpresaConFunciones = datos.datos.empresa_activa;
  const esAdmin = puede("soporte.autorizar", empresa.rol as Actor);
  // Antes de pedirle nada más a la API: sin la segunda clave, la API responde SEGUNDO_FACTOR_REQUERIDO a un Administrador (B10).
  if (debeActivarSegundaClave({ ...sesion, esAdministrador: esAdmin })) redirect(`${RUTA_SEGUNDA_CLAVE}?motivo=duenos`);
  const abastin = await llamarApi<{ aviso: string | null; uso: Uso }>("/api/v1/abastin/estado");
  // Una sesión abierta antes de activar la segunda clave no la verificó: hay que volver a entrar con el código.
  if (!abastin.ok && abastin.error.codigo === "SEGUNDO_FACTOR_REQUERIDO") redirect("/entrar?error=sesion");
  const noLeidos = await llamarApi<{ datos: unknown[] }>(`/api/v1/notificaciones?no_leidas=true&limite=${MAXIMO_CONTADOR + 1}`);
  const publicos = empresa.prueba_vencida ? await llamarApi<{ precios: Precios }>("/api/v1/precios") : null;
  const plan = empresa.plan_codigo === "prueba" ? "Prueba gratis" : `Plan ${NOMBRE_PLAN[empresa.plan_codigo] ?? empresa.plan_codigo}`;
  const extras: Enlace[] = [];
  if (empresa.funciones?.red_multisucursal) extras.push({ ruta: "/traslados", texto: "Traslados", trazo: TRAZO_TRASLADOS });
  if (esAdmin) extras.push({ ruta: "/plan", texto: "Plan y soporte", trazo: TRAZO_PLAN });
  // Recordatorio de agendar la reunión de puesta en marcha (01 RF-PLAT-074.CA7): solo el Administrador y solo con una
  // contratación Premium o Corporativo sin reunión. Gratis no ve nada.
  const reunion = esAdmin ? await llamarApi<{ habilitada: boolean; pendiente_agendar: boolean }>("/api/v1/reunion_puesta_en_marcha") : null;
  const avisoReunion =
    reunion?.ok && reunion.datos.habilitada && reunion.datos.pendiente_agendar ? (
      <div className="aviso alerta franja-reunion" role="status">
        <p>
          <strong>Agenda tu reunión de puesta en marcha.</strong> Ahí integramos tu sistema de ventas y stock con Abasto.
        </p>
        <Link href="/plan/agendar" className="btn peq">
          Elegir horario
        </Link>
      </div>
    ) : null;
  return (
    <MarcoFlujo
      empresa={empresa.nombre_fantasia}
      detalle={`${sesion.nombre} · ${ROLES[empresa.rol] ?? empresa.rol} · ${plan}`}
      rol={empresa.rol as Actor}
      avisoAbastin={abastin.ok ? abastin.datos.aviso : null}
      usoAbastin={abastin.ok ? abastin.datos.uso : null}
      extras={extras}
      noLeidos={noLeidos.ok ? noLeidos.datos.datos.length : 0}
      aviso={
        <>
          {avisoReunion}
          <AvisoPrueba venceEn={empresa.prueba_vence_en ?? null} vencida={empresa.prueba_vencida ?? false} esAdmin={esAdmin} precios={publicos?.ok ? publicos.datos.precios : null} />
        </>
      }
    >
      {children}
    </MarcoFlujo>
  );
}
