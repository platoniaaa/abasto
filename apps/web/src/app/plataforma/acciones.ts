"use server";

import { randomUUID } from "node:crypto";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { COOKIE_ACCESO_SOPORTE, llamarApi } from "../../lib/api";
import { dejarAviso } from "../../lib/aviso_pagina";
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
  corregir_transferencia: "Monto guardado. El correo a los Administradores está en camino.",
  anular_transferencia: "Transferencia anulada. Quedó en la auditoría con su motivo.",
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
      descuento_dias_clp: texto(datos, "descuento_dias_clp") ?? undefined,
    };
  if (paso === "anular_transferencia") cuerpo = { motivo: texto(datos, "motivo") ?? "" };
  if (paso === "corregir_transferencia") {
    await exigirCodigo(datos, destino);
    cuerpo = {
      precio_acordado_clp: texto(datos, "precio_acordado_clp") ?? "",
      puesta_en_marcha_uf: texto(datos, "puesta_en_marcha_uf") ?? undefined,
      motivo: texto(datos, "motivo") ?? "",
      descuento_dias_clp: texto(datos, "descuento_dias_clp") ?? undefined,
    };
  }
  const r = await llamarApi<{ aviso_en_cola?: boolean } | undefined>(`/api/v1/plataforma/solicitudes_plan_pago/${id}/${paso}`, {
    metodo: "POST",
    cuerpo,
    revision,
    idempotencia: randomUUID(),
  });
  const sinCola = r.ok && r.datos?.aviso_en_cola === false;
  volver(destino, r, sinCola ? "Monto guardado. Intentamos avisar por correo a los Administradores: confirma con ellos que les llegó." : (LISTO[paso] ?? "Listo."));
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
  const campos = ["banco", "tipo_cuenta", "numero", "titular", "rut", "correo"].map((c) => [c, texto(datos, `cuenta_${c}`)] as const).filter(([, v]) => v !== null);
  const otros = texto(datos, "cuenta_otros");
  const cuenta = campos.length > 0 ? { ...Object.fromEntries(campos), otros } : null;
  const r = await llamarApi("/api/v1/plataforma/precios", {
    metodo: "PUT",
    cuerpo: {
      pago: plan("pago"),
      corporativo: plan("corporativo"),
      transferencia_cuenta: cuenta,
      // Sin campos, queda el texto: lo ven los clientes, pero no alcanza para cobrar por transferencia.
      transferencia_datos: cuenta ? null : otros,
      transferencia_plazo_confirmacion_dias: entero(datos, "transferencia_plazo_confirmacion_dias") ?? 5,
      enlace_agenda: texto(datos, "enlace_agenda"),
      motivo: texto(datos, "motivo") ?? "",
    },
    revision: entero(datos, "revision") ?? 0,
  });
  volver("/plataforma/precios", r, "Guardé los precios. Rigen desde ya en la portada y en /plan.");
}

/** Disponibilidad de la agenda propia (01 RF-PLAT-074.CA1): franjas «día hh:mm-hh:mm» y bloqueos «desde hasta motivo», una por línea. */
export async function guardarAgenda(datos: FormData) {
  const lineas = (n: string) =>
    (texto(datos, n) ?? "")
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter(Boolean);
  const franjas = lineas("franjas").map((l) => {
    const [dia, rango] = l.split(/\s+/);
    const [horaInicio, horaFin] = (rango ?? "").split("-");
    return { dia_semana: Number(dia), hora_inicio: horaInicio, hora_fin: horaFin };
  });
  const bloqueos = lineas("bloqueos").map((l) => {
    const [desde, hasta, ...motivo] = l.split(/\s+/);
    return { fecha_desde: desde, fecha_hasta: hasta ?? desde, motivo: motivo.join(" ") || null };
  });
  const r = await llamarApi("/api/v1/plataforma/agenda", {
    metodo: "PUT",
    cuerpo: {
      duracion_minutos: entero(datos, "duracion_minutos"),
      margen_minutos: entero(datos, "margen_minutos"),
      anticipacion_minima_horas: entero(datos, "anticipacion_minima_horas"),
      anticipacion_maxima_dias_corridos: entero(datos, "anticipacion_maxima_dias_corridos"),
      cambio_hasta_horas: entero(datos, "cambio_hasta_horas"),
      enlace_videollamada: texto(datos, "enlace_videollamada"),
      franjas,
      bloqueos,
    },
    revision: entero(datos, "revision") ?? 0,
  });
  volver("/plataforma/agenda", r, "Guardé la agenda. Los horarios libres cambian desde ya.");
}

/** El fundador cancela una reunión con motivo (01 RF-PLAT-074.CA6). */
export async function cancelarReunion(id: string, revision: number, datos: FormData) {
  const r = await llamarApi(`/api/v1/plataforma/reuniones/${id}/cancelar`, {
    metodo: "POST",
    cuerpo: { motivo: texto(datos, "motivo") ?? "" },
    revision,
    idempotencia: randomUUID(),
  });
  volver("/plataforma/agenda", r, "Cancelé la reunión y avisé al cliente.");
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

/** Reanudar el envío de OC por correo pausado por rebotes o quejas (04 RF-COM-024.CA5; 01 RF-ADM-030.CA2), auditado. */
export async function reanudarCorreoOc(empresaId: string, datos: FormData) {
  const r = await llamarApi(`/api/v1/plataforma/empresas/${empresaId}/reanudar_correo_oc`, {
    metodo: "POST",
    idempotencia: randomUUID(),
    cuerpo: { nota: texto(datos, "nota") },
  });
  volver(`/plataforma/empresas/${empresaId}`, r, "Reanudaste el envío de OC por correo de la empresa.");
}

/** Programar el borrado a pedido escrito de la empresa (01 RF-ADM-021), con el código del fundador. */
export async function programarBorradoEmpresa(empresaId: string, revision: number, datos: FormData) {
  const destino = `/plataforma/empresas/${empresaId}`;
  await exigirCodigo(datos, destino);
  const r = await llamarApi(`/api/v1/plataforma/empresas/${empresaId}/solicitar_eliminacion`, {
    metodo: "POST",
    revision,
    idempotencia: randomUUID(),
    cuerpo: {
      confirmacion_nombre: String(datos.get("confirmacion_nombre") ?? ""),
      motivo: texto(datos, "motivo") ?? "",
      referencia_pedido_escrito: texto(datos, "referencia_pedido_escrito") ?? "",
    },
  });
  volver(destino, r, "Borrado programado. Les avisamos a los Administradores.");
}

/** Cancelar el borrado dentro del plazo (01 RF-PLAT-082): la empresa vuelve a como estaba. */
export async function cancelarBorradoEmpresa(empresaId: string, revision: number, datos: FormData) {
  const destino = `/plataforma/empresas/${empresaId}`;
  await exigirCodigo(datos, destino);
  const r = await llamarApi(`/api/v1/plataforma/empresas/${empresaId}/cancelar_eliminacion`, { metodo: "POST", revision, idempotencia: randomUUID() });
  volver(destino, r, "Borrado cancelado. Les avisamos a los Administradores.");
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

/** Restablecer la segunda clave de una persona que perdió el celular (01 RF-ADM-043; B10): correo exacto, motivo y tu código.
 * /plataforma lee su aviso de la cookie, no de la dirección (revisión 12-12-2026 #4): con `?ok=` esta acción no daba señal. */
export async function restablecerSegundaClave(datos: FormData) {
  const codigo = await verificarCodigoDeLaSesion(String(datos.get("codigo_2fa") ?? ""));
  if (codigo && !codigo.ok) {
    await dejarAviso("/plataforma", { error: codigo.error });
    redirect("/plataforma");
  }
  const r = await llamarApi("/api/v1/plataforma/segunda_clave/restablecer", {
    metodo: "POST",
    cuerpo: { correo: texto(datos, "correo") ?? "", motivo: texto(datos, "motivo") ?? "" },
  });
  await dejarAviso(
    "/plataforma",
    r.ok
      ? { ok: "Restablecí la segunda clave. La persona la configura de nuevo al entrar; sus sesiones se cerraron." }
      : { error: r.error?.campos?.[0]?.mensaje ?? r.error?.mensaje ?? "Algo falló." },
  );
  redirect("/plataforma");
}

/** B10: el fundador marca si Meta ya aprobó una plantilla de WhatsApp (su lista; no cambia el envío). */
export async function marcarPlantillaWhatsapp(nombre: string, aprobada: boolean) {
  const r = await llamarApi(`/api/v1/plataforma/whatsapp/plantillas/${encodeURIComponent(nombre)}`, { metodo: "POST", cuerpo: { aprobada } });
  volver("/plataforma/whatsapp", r, aprobada ? `Marqué ${nombre} como aprobada.` : `Desmarqué ${nombre}.`);
}
