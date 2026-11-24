import "server-only";

// Confirmar la identidad antes de descargar los datos o pedir/cancelar el borrado de la empresa (06 RF-SEG-012.CA1): con el código
// de la segunda clave si la persona la tiene activa, y si no con su contraseña. La API vuelve a exigirlo con el token.
import { reautenticar } from "./acciones";
import { verificarCodigoDeLaSesion } from "./codigo_sesion";
import { sesionActual } from "./sesion";

export const TEXTO_CONTRASENA_MALA = "La contraseña no es correcta.";
export const TEXTO_SIN_SESION = "Tu sesión terminó. Vuelve a entrar.";
const MENSAJES: Record<string, string> = {
  sin_sesion: TEXTO_SIN_SESION,
  contrasena_incorrecta: TEXTO_CONTRASENA_MALA,
  sin_contrasena: "Tu cuenta entra con Google o Microsoft. Cierra sesión, vuelve a entrar y repite esta acción dentro de 10 minutos.",
  bloqueada: "Bloqueamos tu cuenta por unos minutos por varios intentos fallidos. Vuelve a intentarlo después.",
};

/** El mensaje de error, o `null` si la identidad quedó confirmada (o si no escribió nada: la API dirá si hace falta). */
export async function confirmarIdentidad(datos: FormData): Promise<string | null> {
  const sesion = await sesionActual();
  if (!sesion) return TEXTO_SIN_SESION;
  if (sesion.segundaClave) {
    const codigo = await verificarCodigoDeLaSesion(String(datos.get("codigo_2fa") ?? ""));
    return codigo && !codigo.ok ? codigo.error : null;
  }
  const contrasena = String(datos.get("contrasena") ?? "");
  // Quien acaba de entrar (por ejemplo con Google, sin contraseña) ya está reautenticado: la API lo comprueba.
  if (contrasena === "") return null;
  const r = await reautenticar(contrasena);
  return r.ok ? null : (MENSAJES[r.motivo] ?? TEXTO_CONTRASENA_MALA);
}
