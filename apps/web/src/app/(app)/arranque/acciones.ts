"use server";

import { randomUUID } from "node:crypto";

import { revalidatePath } from "next/cache";
import { redirect, unstable_rethrow } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { reportarError } from "../../../lib/reportar";
import { MENSAJE_RUBRO, esRubro } from "../../(acceso)/crear-empresa/negocio";
import { PREGUNTAS_PARA_AFINAR, RESPUESTAS_BIENVENIDA } from "./catalogo";
import type { EstadoAfinar, EstadoBienvenida } from "./estado";
import { aplicarAEmpresa, guardarEnArranque, guardarRespuesta, type Valor } from "./respuestas";

/** La persona confirmó esta respuesta. Devuelve el error para mostrarlo, o `null`. */
export async function confirmar(codigo: string, valor: Valor): Promise<string | null> {
  return guardarRespuesta(llamarApi, codigo, valor);
}

export async function terminar(omitir: boolean): Promise<void> {
  if (!omitir) {
    await llamarApi("/api/v1/onboarding/completar", { metodo: "POST" });
    return;
  }
  const actual = await llamarApi<{ revision: number }>("/api/v1/onboarding");
  if (actual.ok) await llamarApi("/api/v1/onboarding/omitir", { metodo: "POST", revision: actual.datos.revision, idempotencia: randomUUID() });
}

/** Corre algo que puede fallar sin aviso (red, plazo): lo manda al monitoreo y devuelve `siFalla`. */
async function intentar<T>(paso: () => Promise<T>, siFalla: T): Promise<T> {
  try {
    return await paso();
  } catch (error) {
    unstable_rethrow(error); // las redirecciones de Next.js no son errores
    await reportarError(error);
    return siFalla;
  }
}

const RUBRO_NO_SE_GUARDO = "No pude guardar a qué se dedica tu empresa. Prueba de nuevo.";

/** El rubro que el alta no alcanzó a guardar: a la ficha de la empresa y a OB01 (con el nombre que ya tiene). */
async function guardarRubro(rubro: string): Promise<string | null> {
  const ficha = await llamarApi<{ nombre_fantasia: string }>("/api/v1/empresa");
  if (!ficha.ok) return ficha.error.mensaje;
  return (
    (await aplicarAEmpresa(llamarApi, { rubro })) ??
    (await guardarEnArranque(llamarApi, "OB01", { nombre_fantasia: ficha.datos.nombre_fantasia, rubro }))
  );
}

const NO_SE_GUARDO = "No pude guardar tu respuesta. Prueba de nuevo, o elige «No lo sé todavía» y la cambias después en Configuración.";

/**
 * La bienvenida: guarda la única respuesta (si la hay), deja el arranque completado para que no vuelva a aparecer y lleva a Inicio.
 * Con «No lo sé todavía», o sin respuesta, no guarda nada y rige el valor por defecto. Solo vuelve si no pudo guardar la respuesta.
 */
export async function empezar(_previo: EstadoBienvenida, datos: FormData): Promise<EstadoBienvenida> {
  const elegida = RESPUESTAS_BIENVENIDA.find((r) => r.valor === datos.get("dolor"));
  const nivel = elegida?.nivel ?? null;
  const rubro = datos.get("rubro");
  const elegidoRubro = esRubro(rubro) ? rubro : "";
  if (datos.get("pedir_rubro") === "si") {
    if (!esRubro(rubro)) return { error: MENSAJE_RUBRO, dolor: elegida?.valor ?? "", rubro: "" };
    const fallo = await intentar(() => guardarRubro(rubro), RUBRO_NO_SE_GUARDO);
    if (fallo !== null) return { error: RUBRO_NO_SE_GUARDO, dolor: elegida?.valor ?? "", rubro };
  }
  if (elegida && nivel !== null) {
    const fallo = await intentar(() => confirmar("OB15", { nivel_servicio: nivel }), NO_SE_GUARDO);
    if (fallo !== null) return { error: NO_SE_GUARDO, dolor: elegida.valor, ...(elegidoRubro ? { rubro: elegidoRubro } : {}) };
    // Es la misma pregunta que OB02: queda respondida para no hacérsela otra vez en Configuración. Si no se guarda, sigue igual.
    const dolor = elegida.valor;
    await intentar(() => confirmar("OB02", { dolor_principal: dolor }), null);
  }
  // Si no se pudo marcar como completado, la bienvenida vuelve a aparecer al entrar: no se detiene a la persona por eso.
  await intentar(() => terminar(false), undefined);
  redirect("/inicio");
}

/** «Afinar las sugerencias» (Configuración): guarda una respuesta del arranque cuando la persona quiera, con las mismas reglas. */
export async function afinar(codigo: string, _previo: EstadoAfinar, datos: FormData): Promise<EstadoAfinar> {
  const pregunta = PREGUNTAS_PARA_AFINAR.find((p) => p.codigo === codigo && !p.porProveedor);
  if (!pregunta) return { error: "Esta pregunta no se responde aquí.", guardado: null };
  const valor: Valor = {};
  for (const campo of pregunta.campos) {
    const escrito = String(datos.get(campo.nombre) ?? "").trim();
    if (escrito === "") {
      if (!campo.opcional) return { error: `Falta «${campo.etiqueta}».`, guardado: null };
      continue;
    }
    if (campo.tipo === "numero") {
      const numero = Number(escrito);
      if (!Number.isFinite(numero) || numero < 0) return { error: `«${campo.etiqueta}» va en números, desde 0.`, guardado: null };
      valor[campo.nombre] = numero;
    } else if (campo.tipo === "opciones") {
      if (!campo.opciones?.some(([opcion]) => opcion === escrito)) return { error: `Elige una de las opciones de «${campo.etiqueta}».`, guardado: null };
      valor[campo.nombre] = escrito;
    } else {
      valor[campo.nombre] = escrito;
    }
  }
  const fallo = await intentar(() => confirmar(codigo, valor), "No pude guardar tu respuesta. Prueba de nuevo.");
  if (fallo !== null) return { error: fallo, guardado: null };
  revalidatePath("/configuracion");
  return { error: null, guardado: valor };
}
