import "../maqueta.css";
import "../plataforma.css";

import { cookies, headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";
import { type ReactNode, Suspense } from "react";

import { COOKIE_ACCESO_SOPORTE, llamarApi } from "../../lib/api";
import { debeActivarSegundaClave, debeCodigoDeSesion, RUTA_CODIGO_DE_SESION, RUTA_SEGUNDA_CLAVE } from "../../lib/auth/segunda_clave";
import { type SesionWeb, sesionActual } from "../../lib/auth/sesion";
import { MAXIMO_CONTADOR } from "../../lib/avisos";
import { type Cupo, RUTA_ACEPTAR_TERMINOS, type SesionApi } from "../../lib/entrada";
import { type Actor, puede } from "../../lib/permisos";
import { CABECERA_RUTA, entradaPara } from "../../lib/volver_a";
import { type Enlace, MarcoFlujo } from "./MarcoFlujo";
import type { Uso } from "./PanelAbastin";
import { NOMBRE_PLAN } from "../../lib/planes";
import { salirDeSoporte } from "./soporte";
import { ocultarRebotes } from "./acciones";
import { type AvisoCobro, AvisosDelPlan, type CorreoRebotado, rebotesSinVer } from "../../componentes/plan/Cobro";
import { COOKIE_REBOTES_VISTOS } from "../../lib/rebotes";
import { FranjaEjemplo } from "../../componentes/ejemplo/FranjaEjemplo";
import { CargaInicial } from "../../componentes/app/CargaInicial";

const ROLES: Record<string, string> = { administrador: "Administrador", comprador: "Comprador", encargado_sucursal: "Encargado de sucursal" };
type SesionSoporte = { empresa_id: string; nombre_fantasia: string; alcance: string; vence_en: string; plan_codigo: string };
type EmpresaConFunciones = NonNullable<SesionApi["empresa_activa"]> & { funciones?: Record<string, boolean> };

const fecha = (iso: string) =>
  new Date(iso).toLocaleString("es-CL", { timeZone: "America/Santiago", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });

/** El super-admin solo entra aquí en modo soporte, con la franja fija de 01 RF-ADM-041.CA2. */
function marcoDeSoporte(children: ReactNode, nombre: string, d: SesionSoporte) {
  const alcance = d.alcance === "lectura" ? "Solo ver" : "Ver y cambiar";
  const extras: Enlace[] = d.plan_codigo === "pago" ? [{ ruta: "/traslados", texto: "Traslados", icono: "traslados" }] : [];
  const franja = (
    <div className="franja-soporte" role="status">
      <span>
        <strong>Modo soporte en {d.nombre_fantasia}.</strong> {alcance}, vence el {fecha(d.vence_en)}.
      </span>
      <form action={salirDeSoporte.bind(null, d.empresa_id)}>
        <button className="btn sec2 peq" type="submit">
          Salir
        </button>
      </form>
    </div>
  );
  return (
    <MarcoFlujo empresa={d.nombre_fantasia} persona={nombre} cargo="Equipo de Abasto" insignia={alcance} avisoAbastin={null} extras={extras} soporte={franja}>
      {children}
    </MarcoFlujo>
  );
}

/** Los límites que, alcanzados, dejan algo en pausa. Sucursales y usuarios llenos son lo normal en Gratis (se detiene solo al
 * agregar) y el historial se alcanza solo con el tiempo (lo dice el pie de cada pantalla). */
const SE_AVISAN: ReadonlySet<Cupo["clave"]> = new Set(["limite_productos", "limite_proveedores", "limite_cargas_mes", "limite_mensajes_abastin_mes"]);

/** Gratis para siempre (25-11-2026): solo aparece si un límite que deja algo en pausa está alcanzado, con el texto que manda la
 * API. Nada se bloquea aquí. */
export function AvisoLimite({ cupos, esAdmin }: { cupos: Cupo[]; esAdmin: boolean }) {
  const alcanzados = cupos.filter((c) => c.alcanzado && c.texto && SE_AVISAN.has(c.clave));
  if (alcanzados.length === 0) return null;
  return (
    <div className="aviso info franja-prueba" role="status">
      {alcanzados.map((c) => (
        <p key={c.clave} className="sin-margen">
          {c.texto}
        </p>
      ))}
      {esAdmin && (
        <Link href="/plan" className="btn sec2 peq">
          Ver planes
        </Link>
      )}
    </div>
  );
}

/** Lo que decide quién entra y a qué marco, resuelto antes de empezar la respuesta. */
export type Acceso =
  | { tipo: "soporte"; sesion: SesionWeb; soporte: SesionSoporte }
  | { tipo: "empresa"; sesion: SesionWeb; empresa: EmpresaConFunciones; esAdmin: boolean; abastin: Awaited<ReturnType<typeof llamarApi<{ aviso: string | null; uso: Uso }>>> };

/**
 * Las comprobaciones que pueden redirigir: sesión válida, segunda clave, empresa activa, empresa por eliminar, términos y estado del asistente.
 * Corren en el layout ANTES del Suspense: así un `redirect()` sale como un 307 de verdad y no como un redirect del navegador
 * dentro de una respuesta ya empezada (que llega con 200). Lo pesado (avisos, contadores, reunión) queda dentro del Suspense.
 */
export async function verificarAcceso(): Promise<Acceso> {
  const sesion = await sesionActual();
  if (!sesion) redirect(entradaPara((await headers()).get(CABECERA_RUTA)));
  // Quien activó la segunda clave y entró sin el código (con Google o Microsoft) lo escribe antes de ver nada (revisión #12).
  if (debeCodigoDeSesion(sesion)) redirect(RUTA_CODIGO_DE_SESION);
  if (sesion.esSuperAdmin) {
    if (debeActivarSegundaClave(sesion)) redirect(`${RUTA_SEGUNDA_CLAVE}?motivo=plataforma`);
    if (!(await cookies()).get(COOKIE_ACCESO_SOPORTE)?.value) redirect("/plataforma");
    const s = await llamarApi<SesionSoporte>("/api/v1/soporte/sesion");
    if (!s.ok) redirect("/plataforma/soporte-terminado");
    return { tipo: "soporte", sesion, soporte: s.datos };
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
  return { tipo: "empresa", sesion, empresa, esAdmin, abastin };
}

/**
 * El marco de la app. Primero se comprueba el acceso (`verificarAcceso`, que redirige con un 307 real); después, mientras
 * llega lo demás (avisos, contadores, la primera pantalla), se ve la pantalla azul de carga (componentes/app/CargaInicial).
 * El Suspense va aquí y no en el layout raíz para que la portada y las páginas públicas pinten su propio contenido desde el
 * primer cuadro. Al navegar dentro de la app este layout no se vuelve a montar, así que la pantalla azul sale solo al abrir
 * la app o al entrar a ella desde otra parte de la web.
 *
 * Costo asumido (guía de streaming de Next.js 16): una vez empieza la respuesta el código HTTP queda en 200. Por eso los
 * redirects del marco van antes del Suspense; un `notFound()` dentro de una página de la app (órdenes y traslados que no
 * existen) llega como 200 con la pantalla «no encontrado» y `noindex`: son páginas con sesión, que no se indexan.
 */
export default async function LayoutFlujo({ children }: { children: ReactNode }) {
  const acceso = await verificarAcceso();
  return (
    <Suspense fallback={<CargaInicial />}>
      <MarcoApp acceso={acceso}>{children}</MarcoApp>
    </Suspense>
  );
}

export async function MarcoApp({ children, acceso }: { children: ReactNode; acceso: Acceso }) {
  if (acceso.tipo === "soporte") return marcoDeSoporte(children, acceso.sesion.nombre, acceso.soporte);
  const { sesion, empresa, esAdmin, abastin } = acceso;
  const noLeidos = await llamarApi<{ datos: unknown[] }>(`/api/v1/notificaciones?no_leidas=true&limite=${MAXIMO_CONTADOR + 1}`);
  const plan = ["gratis", "prueba"].includes(empresa.plan_codigo) ? "Gratis para siempre" : `Plan ${NOMBRE_PLAN[empresa.plan_codigo] ?? empresa.plan_codigo}`;
  const extras: Enlace[] = [];
  if (empresa.funciones?.red_multisucursal) extras.push({ ruta: "/traslados", texto: "Traslados", icono: "traslados" });
  if (esAdmin) extras.push({ ruta: "/plan", texto: "Plan y soporte", icono: "plan" });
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
  // Pago atrasado (solo con el cobro encendido) y correos rebotados (docs/superpowers/specs/2026-11-27-cobro.md): solo el
  // Administrador, que es quien puede pagar y corregir direcciones.
  const avisosPlan = esAdmin ? await llamarApi<{ cobro: AvisoCobro | null; correos_rebotados: CorreoRebotado[] }>("/api/v1/plan/avisos") : null;
  const vistos = (await cookies()).get(COOKIE_REBOTES_VISTOS)?.value;
  const avisoCobro = avisosPlan?.ok ? (
    <AvisosDelPlan cobro={avisosPlan.datos.cobro} rebotados={rebotesSinVer(avisosPlan.datos.correos_rebotados, vistos)} ocultarRebotes={ocultarRebotes} />
  ) : null;
  return (
    <MarcoFlujo
      empresa={empresa.nombre_fantasia}
      persona={sesion.nombre}
      cargo={ROLES[empresa.rol] ?? empresa.rol}
      insignia={plan}
      rol={empresa.rol as Actor}
      avisoAbastin={abastin.ok ? abastin.datos.aviso : null}
      usoAbastin={abastin.ok ? abastin.datos.uso : null}
      enviaPedidos={empresa.funciones?.envio_pedidos_proveedor === true}
      extras={extras}
      noLeidos={noLeidos.ok ? noLeidos.datos.datos.length : 0}
      aviso={
        <>
          {avisoReunion}
          {avisoCobro}
          <AvisoLimite cupos={empresa.cupos ?? []} esAdmin={esAdmin} />
          <FranjaEjemplo />
        </>
      }
    >
      {children}
    </MarcoFlujo>
  );
}
