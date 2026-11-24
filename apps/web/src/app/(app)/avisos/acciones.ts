"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { type AvisoBandeja, codigoDeError, idDeAviso, rutaDeAviso } from "../../../lib/avisos";

/** Marca leído el aviso y abre lo que lo causó, si tiene pantalla. La ruta sale del aviso que devuelve la API, no del formulario. */
export async function abrirAviso(datos: FormData) {
  const id = idDeAviso(datos.get("id"));
  if (id === null) redirect("/avisos");
  const r = await llamarApi<AvisoBandeja>(`/api/v1/notificaciones/${id}/marcar_leida`, { metodo: "POST" });
  if (!r.ok) redirect(`/avisos?error=${codigoDeError(r.error.codigo)}`);
  revalidatePath("/avisos");
  redirect(rutaDeAviso(r.datos) ?? "/avisos");
}

export async function marcarTodos() {
  const r = await llamarApi("/api/v1/notificaciones/marcar_todas_leidas", { metodo: "POST" });
  if (!r.ok) redirect(`/avisos?error=${codigoDeError(r.error.codigo)}`);
  revalidatePath("/avisos");
  redirect("/avisos");
}
