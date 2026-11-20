"use server";

import { randomUUID } from "node:crypto";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { COOKIE_ACCESO_SOPORTE, llamarApi } from "../../lib/api";
import { verificarCodigoDeLaSesion } from "../../lib/auth/codigo_sesion";

const texto = (d: FormData, n: string) => String(d.get(n) ?? "").trim() || null;
const entero = (d: FormData, n: string) => {
  const v = texto(d, n);
  return v === null ? undefined : Number(v);
};

type Resultado = { ok: boolean; error?: { mensaje: string; campos?: { mensaje: string }[] } };

function volver(destino: string, r: Resultado, ok: string): never {
  const q = r.ok ? `ok=${encodeURIComponent(ok)}` : `error=${encodeURIComponent(r.error?.campos?.[0]?.mensaje ?? r.error?.mensaje ?? "Algo falló.")}`;
  redirect(`${destino}${destino.includes("?") ? "&" : "?"}${q}`);
}

/** B10: las acciones delicadas del panel (precios, integración, restablecer la 2FA) verifican antes el código del fundador. */
async function exigirCodigo(datos: FormData, destino: string): Promise<void> {
  const codigo = await verificarCodigoDeLaSesion(String(datos.get("codigo_2fa") ?? ""));
  if (codigo && !codigo.ok) volver(destino, { ok: false, error: { mensaje: codigo.error } }, "");
}

const LISTO: Record<string, string> = {
  agendar: "Llamada agendada.",
  integrar: "Solicitud en integración: la empresa ya funciona con las funciones de Pago.",
  activar: "Plan activado.",
  descartar: "Solicitud descartada.",
  confirmar_transferencia: "Transferencia confirmada. Le avisamos al cliente.",
};

/** Avanza una solicitud: agendar, integrar, activar o descartar (01 RF-ADM-011 y RF-ADM-012). */
export async function avanzarSolicitud(id: string, revision: number, paso: string, destino: string, datos: FormData) {
  let cuerpo: Record<string, unknown> | undefined;
  if (paso === "agendar") cuerpo = { fecha_llamada: texto(datos, "fecha_llamada") };
  if (paso === "descartar") cuerpo = { motivo_descarte: texto(datos, "motivo_descarte"), motivo_descarte_texto: texto(datos, "motivo_descarte_texto") };
  if (paso === "activar")
    cuerpo = {
      precio_acordado_clp: texto(datos, "precio_acordado_clp") ?? "",
      forma_cobro: texto(datos, "forma_cobro"),
      limite_sucursales: entero(datos, "limite_sucursales"),
      limite_usuarios: entero(datos, "limite_usuarios"),
      motivo: texto(datos, "motivo"),
    };
  const r = await llamarApi(`/api/v1/plataforma/solicitudes_plan_pago/${id}/${paso}`, { metodo: "POST", cuerpo, revision, idempotencia: randomUUID() });
  volver(destino, r, LISTO[paso] ?? "Listo.");
}

/** Decisión del fundador del 17-11-2026: alarga la prueba de una empresa desde su término (o desde hoy si ya venció). */
export async function extenderPrueba(empresaId: string, datos: FormData) {
  const r = await llamarApi(`/api/v1/plataforma/empresas/${empresaId}/prueba/extender`, {
    metodo: "POST",
    idempotencia: randomUUID(),
    cuerpo: { dias: entero(datos, "dias"), motivo: texto(datos, "motivo") },
  });
  volver(`/plataforma/empresas/${empresaId}`, r, `Prueba extendida en ${texto(datos, "dias")} días.`);
}

export async function anotarSolicitud(id: string, revision: number, destino: string, datos: FormData) {
  const r = await llamarApi(`/api/v1/plataforma/solicitudes_plan_pago/${id}`, { metodo: "PATCH", cuerpo: { notas: texto(datos, "notas") }, revision });
  volver(destino, r, "Notas guardadas.");
}

export async function registrarContactoDirecto(empresaId: string, datos: FormData) {
  const r = await llamarApi("/api/v1/plataforma/solicitudes_plan_pago", {
    metodo: "POST",
    idempotencia: randomUUID(),
    cuerpo: {
      empresa_id: empresaId,
      contacto_nombre: texto(datos, "contacto_nombre"),
      contacto_correo: texto(datos, "contacto_correo"),
      contacto_telefono: texto(datos, "contacto_telefono"),
      fecha_llamada: texto(datos, "fecha_llamada"),
    },
  });
  volver(`/plataforma/empresas/${empresaId}`, r, "Contacto directo registrado con la llamada agendada.");
}

export async function pedirAcceso(empresaId: string, datos: FormData) {
  const r = await llamarApi("/api/v1/plataforma/accesos_soporte", {
    metodo: "POST",
    idempotencia: randomUUID(),
    cuerpo: { empresa_id: empresaId, alcance: texto(datos, "alcance"), duracion_horas: entero(datos, "duracion_horas"), motivo: texto(datos, "motivo") },
  });
  volver(`/plataforma/empresas/${empresaId}`, r, "Pedimos el acceso. Lo tiene que autorizar un Administrador de la empresa.");
}

export async function terminarAcceso(empresaId: string, accesoId: string, revision: number) {
  const r = await llamarApi(`/api/v1/plataforma/accesos_soporte/${accesoId}/terminar`, { metodo: "POST", revision, idempotencia: randomUUID() });
  volver(`/plataforma/empresas/${empresaId}`, r, "Acceso terminado.");
}

export async function guardarIntegracion(empresaId: string, revision: number, datos: FormData) {
  await exigirCodigo(datos, `/plataforma/empresas/${empresaId}`);
  const r = await llamarApi(`/api/v1/plataforma/empresas/${empresaId}/integracion`, {
    metodo: "PUT",
    revision,
    cuerpo: { estado: texto(datos, "estado"), notas: texto(datos, "notas") },
  });
  volver(`/plataforma/empresas/${empresaId}`, r, "Integración guardada.");
}

/** "Entrar en modo soporte" (01 RF-ADM-041.CA1): registra el inicio y deja el acceso en una cookie del servidor. */
export async function entrarEnSoporte(empresaId: string, accesoId: string) {
  const r = await llamarApi("/api/v1/soporte/entrar", { metodo: "POST", accesoSoporte: accesoId });
  if (!r.ok) volver(`/plataforma/empresas/${empresaId}`, r, "");
  (await cookies()).set(COOKIE_ACCESO_SOPORTE, accesoId, { httpOnly: true, sameSite: "lax", path: "/", maxAge: 12 * 3600 });
  redirect("/inicio");
}

const uf = (d: FormData, n: string) => {
  const v = texto(d, n);
  return v === null ? null : Number(v.replace(",", "."));
};

/** Precios en UF + IVA y condiciones de contratación (decisión del fundador del 18-11-2026): filas nuevas de configuración. */
export async function guardarPrecios(datos: FormData) {
  await exigirCodigo(datos, "/plataforma/precios");
  const plan = (c: string) => ({
    mensual_uf: uf(datos, `${c}_mensual_uf`),
    sucursal_adicional_uf: uf(datos, `${c}_sucursal_adicional_uf`),
    puesta_en_marcha_uf: uf(datos, `${c}_puesta_en_marcha_uf`) ?? 0,
    puesta_en_marcha_gratis_anual: datos.get(`${c}_gratis_anual`) === "1",
  });
  const r = await llamarApi("/api/v1/plataforma/precios", {
    metodo: "PUT",
    cuerpo: {
      pago: plan("pago"),
      corporativo: plan("corporativo"),
      transferencia_datos: texto(datos, "transferencia_datos"),
      transferencia_plazo_confirmacion_dias: entero(datos, "transferencia_plazo_confirmacion_dias") ?? 5,
      enlace_agenda: texto(datos, "enlace_agenda"),
      motivo: texto(datos, "motivo") ?? "",
    },
    revision: entero(datos, "revision") ?? 0,
  });
  volver("/plataforma/precios", r, "Guardé los precios. Rigen desde ya en la portada y en /plan.");
}

/** Suspender o reactivar una empresa (01 RF-PLAT-073.CA4; decisión del fundador del 18-11-2026), auditado. */
export async function suspenderEmpresa(empresaId: string, revision: number, datos: FormData) {
  const r = await llamarApi(`/api/v1/plataforma/empresas/${empresaId}/suspender`, {
    metodo: "POST",
    revision,
    idempotencia: randomUUID(),
    cuerpo: { motivo_suspension: texto(datos, "motivo_suspension"), motivo_suspension_texto: texto(datos, "motivo_suspension_texto") },
  });
  volver(`/plataforma/empresas/${empresaId}`, r, "Empresa suspendida. Le avisamos por correo.");
}

export async function reactivarEmpresa(empresaId: string, revision: number) {
  const r = await llamarApi(`/api/v1/plataforma/empresas/${empresaId}/reactivar`, { metodo: "POST", revision, idempotencia: randomUUID() });
  volver(`/plataforma/empresas/${empresaId}`, r, "Empresa reactivada.");
}

/** Bajar de plan o cambiar las condiciones: plan asignado nuevo, auditado `empresa.condiciones_cambiadas`. */
export async function cambiarPlanEmpresa(empresaId: string, datos: FormData) {
  const r = await llamarApi(`/api/v1/plataforma/empresas/${empresaId}/plan`, {
    metodo: "POST",
    idempotencia: randomUUID(),
    cuerpo: {
      plan_codigo: texto(datos, "plan_codigo") ?? undefined,
      precio_acordado_clp: texto(datos, "precio_acordado_clp") ?? undefined,
      forma_cobro: texto(datos, "forma_cobro") ?? undefined,
      limite_sucursales: entero(datos, "limite_sucursales"),
      limite_usuarios: entero(datos, "limite_usuarios"),
      limite_productos: entero(datos, "limite_productos"),
      motivo: texto(datos, "motivo") ?? "",
    },
  });
  volver(`/plataforma/empresas/${empresaId}`, r, "Plan y condiciones guardados.");
}

/** Tope mensual de gasto de IA de un plan (decisión del fundador del 18-11-2026): una versión nueva del plan, auditada. */
export async function guardarTopeIa(codigo: string, revision: number, datos: FormData) {
  const r = await llamarApi("/api/v1/plataforma/topes_ia", {
    metodo: "PUT",
    cuerpo: { codigo, ia_tope_mensual_usd: uf(datos, "ia_tope_mensual_usd") ?? 0, motivo: texto(datos, "motivo") ?? "" },
    revision,
  });
  volver("/plataforma/precios", r, "Guardé el tope de IA. Rige desde la próxima consulta de cada empresa del plan.");
}

/** Restablecer la segunda clave de una persona que perdió el celular (01 RF-ADM-043; B10): correo exacto, motivo y tu código. */
export async function restablecerSegundaClave(datos: FormData) {
  await exigirCodigo(datos, "/plataforma");
  const r = await llamarApi("/api/v1/plataforma/segunda_clave/restablecer", {
    metodo: "POST",
    cuerpo: { correo: texto(datos, "correo") ?? "", motivo: texto(datos, "motivo") ?? "" },
  });
  volver("/plataforma", r, "Restablecí la segunda clave. La persona la configura de nuevo al entrar; sus sesiones se cerraron.");
}
