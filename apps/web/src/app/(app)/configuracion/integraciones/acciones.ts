"use server";

import { redirect } from "next/navigation";

import { llamarApi } from "../../../../lib/api";
import { type Conector, fuentesDesdeFormulario } from "../../../../lib/integraciones";

const BASE = "/configuracion/integraciones";

type Error = { mensaje: string; campos?: { mensaje: string }[] };

function volver(consulta: Record<string, string | undefined>): never {
  const q = new URLSearchParams(Object.entries(consulta).filter((p): p is [string, string] => Boolean(p[1])));
  redirect(q.size ? `${BASE}?${q}` : BASE);
}

const mensaje = (e: Error) => e.campos?.[0]?.mensaje ?? e.mensaje;

/** Las credenciales del formulario: solo los campos que pide la ficha del conector. Nunca van en la URL ni en registros. */
function credenciales(datos: FormData, campos: string[]): Record<string, string> {
  const salida: Record<string, string> = {};
  for (const c of campos) {
    const v = String(datos.get(`cred_${c}`) ?? "").trim();
    if (v) salida[c] = v;
  }
  return salida;
}

/** Paso 2 del asistente: crea el conector con sus credenciales (o sus fuentes, si es por archivo). */
export async function crearConector(tipo: string, campos: string[], datos: FormData) {
  const configuracion: Record<string, unknown> = {};
  if (tipo === "archivo") configuracion.fuentes = fuentesDesdeFormulario(datos);
  const dias = Number(datos.get("dias_historia_inicial") ?? 0);
  if (dias) configuracion.dias_historia_inicial = dias;
  const r = await llamarApi<{ conector: Conector }>("/api/v1/conectores", {
    metodo: "POST",
    cuerpo: { tipo, credenciales: credenciales(datos, campos), configuracion },
  });
  if (!r.ok) volver({ nuevo: tipo, error: mensaje(r.error) });
  const siguiente = r.datos.conector.ficha.con_api ? "mapear" : undefined;
  volver({ id: r.datos.conector.id, paso: siguiente, ok: siguiente ? undefined : "Conector creado. Ya puedes sincronizar." });
}

/** El receptor muestra su secreto una sola vez: vuelve a la pantalla en la misma respuesta, nunca en la URL. */
export async function crearReceptor(): Promise<{ error?: string; secreto?: string; ruta?: string; id?: string }> {
  const r = await llamarApi<{ conector: Conector; secreto_firma: string }>("/api/v1/conectores", { metodo: "POST", cuerpo: { tipo: "webhook" } });
  if (!r.ok) return { error: mensaje(r.error) };
  return { secreto: r.datos.secreto_firma, ruta: r.datos.conector.receptor?.ruta, id: r.datos.conector.id };
}

export async function rotarSecreto(id: string): Promise<{ error?: string; secreto?: string; ruta?: string; id?: string }> {
  const r = await llamarApi<{ conector: Conector; secreto_firma: string }>(`/api/v1/conectores/${id}/rotar_secreto`, { metodo: "POST" });
  if (!r.ok) return { error: mensaje(r.error) };
  return { secreto: r.datos.secreto_firma, ruta: r.datos.conector.receptor?.ruta, id };
}

/** Paso 3: guarda el mapeo de sucursales y la frecuencia, activa el conector y corre la primera sincronización. */
export async function mapearYActivar(id: string, revision: number, externas: string[], datos: FormData) {
  const mapeo: Record<string, string | null> = {};
  for (const e of externas) mapeo[e] = String(datos.get(`suc_${e}`) ?? "") || null;
  const r = await llamarApi(`/api/v1/conectores/${id}`, {
    metodo: "PATCH",
    revision,
    cuerpo: { mapeo_sucursales: mapeo, frecuencia_minutos: Number(datos.get("frecuencia_minutos") ?? 60), activo: true },
  });
  if (!r.ok) volver({ id, paso: "mapear", error: mensaje(r.error) });
  await sincronizarAhora(id);
}

export async function sincronizarAhora(id: string) {
  const r = await llamarApi<{ resultado: string; mensaje_error: string | null }>(`/api/v1/conectores/${id}/sincronizar`, { metodo: "POST" });
  if (!r.ok) volver({ id, error: mensaje(r.error) });
  if (r.datos.resultado === "fallida") volver({ id, error: r.datos.mensaje_error ?? "La sincronización falló." });
  volver({ id, ok: r.datos.resultado === "exitosa" ? "Sincronización lista." : "Sincronización lista, con avisos: revisa la bitácora." });
}

export async function cambiarCredenciales(id: string, campos: string[], datos: FormData) {
  const r = await llamarApi(`/api/v1/conectores/${id}/credenciales`, { metodo: "POST", cuerpo: { credenciales: credenciales(datos, campos) } });
  if (!r.ok) volver({ id, error: mensaje(r.error) });
  volver({ id, paso: "mapear", ok: "Credenciales guardadas. Probamos la conexión de nuevo." });
}

export async function activar(id: string, revision: number, activo: boolean) {
  const r = await llamarApi(`/api/v1/conectores/${id}`, { metodo: "PATCH", revision, cuerpo: { activo } });
  if (!r.ok) volver({ id, error: mensaje(r.error) });
  volver({ id, ok: activo ? "Conector activado." : "Conector pausado: no se sincroniza hasta que lo actives." });
}

export async function guardarFuentes(id: string, revision: number, datos: FormData) {
  const r = await llamarApi(`/api/v1/conectores/${id}`, {
    metodo: "PATCH",
    revision,
    cuerpo: { configuracion: { fuentes: fuentesDesdeFormulario(datos) }, frecuencia_minutos: Number(datos.get("frecuencia_minutos") ?? 60), activo: true },
  });
  if (!r.ok) volver({ id, error: mensaje(r.error) });
  volver({ id, ok: "Fuentes guardadas." });
}

export async function eliminar(id: string, revision: number) {
  const r = await llamarApi(`/api/v1/conectores/${id}`, { metodo: "DELETE", revision });
  if (!r.ok) volver({ id, error: mensaje(r.error) });
  volver({ ok: "Conector eliminado. Los datos que ya trajo se quedan." });
}
