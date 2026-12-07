// Los enlaces del correo (aprobar, «Ahora no», «Quiero ajustarla») piden sesión. Si la persona no la tiene, Abasto guarda a cuál
// iba en una cookie corta y, después de entrar, la lleva ahí. Solo se guarda una ruta de la lista de abajo: nunca una dirección
// que venga en la consulta sin revisar (sin redirección abierta).
export const COOKIE_VOLVER = "abasto_volver";
export const SEGUNDOS_VOLVER = 15 * 60;
export const CABECERA_RUTA = "x-abasto-ruta";

const RUTA_DE_ENLACE = /^\/(aprobar|ahora-no|ajustar)\/[A-Za-z0-9_-]{16,200}$/;

/** La ruta si es la de uno de esos enlaces (una sola barra, sin consulta ni otro sitio); si no, `null`. */
export function rutaDeRegreso(valor: string | null | undefined): string | null {
  return typeof valor === "string" && RUTA_DE_ENLACE.test(valor) ? valor : null;
}

/** A dónde manda el marco a quien no tiene sesión: a guardar la ruta del enlace y entrar; si no es de un enlace, a entrar. */
export function entradaPara(ruta: string | null | undefined): string {
  const segura = rutaDeRegreso(ruta);
  return segura ? `/entrar/volver?a=${encodeURIComponent(segura)}` : "/entrar";
}
