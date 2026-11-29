// Lo que el alta de la cuenta recuerda entre pantallas: el correo al que se mandó la verificación, lo que la persona escribió (para
// que un error o «Corregir mi correo» no la obligue a escribir de nuevo) y adónde vuelve el enlace del correo. Nunca la contraseña.

/** El correo al que se mandó el enlace de verificación: lo muestra /verificar-correo y lo usa «Reenviar el correo». */
export const COOKIE_CORREO_PENDIENTE = "abasto_correo_pendiente";

/** El nombre y el correo que la persona escribió en /registro. Solo vuelven al formulario tras un error o al corregir el correo. */
export const COOKIE_BORRADOR_REGISTRO = "abasto_registro";

/** Cuándo se pidió el último reenvío de la verificación desde este navegador. */
export const COOKIE_REENVIO_VERIFICACION = "abasto_reenvio_verificacion";

/** Una hora: lo mismo que dura el correo pendiente. */
export const SEGUNDOS_RECORDADOS = 3600;

/** Entre dos reenvíos pedidos desde la pantalla. Además, la API de cuentas no manda más de unos pocos por hora a un mismo correo. */
export const SEGUNDOS_ENTRE_REENVIOS = 60;

/**
 * Adonde vuelve el enlace del correo de verificación. Better Auth ya abrió la sesión (`autoSignInAfterVerification`): /entrar/continuar
 * reparte como después de entrar (sin empresa, a /crear-empresa), en el navegador que abra el enlace, sea cual sea. Si el enlace ya
 * se había usado (o el navegador bloquea las cookies), la sesión no está y /entrar dice que el correo quedó confirmado. Un enlace
 * vencido vuelve con `&error=`.
 */
export const RUTA_TRAS_VERIFICAR = "/entrar/continuar?verificado=1";

/** Las opciones de las galletas del alta: solo del servidor, del mismo sitio y por una hora. */
export const OPCIONES_GALLETA = { httpOnly: true, sameSite: "lax", maxAge: SEGUNDOS_RECORDADOS, path: "/" } as const;

const LARGO_NOMBRE = 80;
const LARGO_CORREO = 254;

export type BorradorRegistro = { nombre: string; correo: string };

/** El borrador como valor de galleta, recortado a lo que acepta el formulario. */
export function valorBorrador({ nombre, correo }: BorradorRegistro): string {
  return JSON.stringify({ nombre: nombre.trim().slice(0, LARGO_NOMBRE), correo: correo.trim().slice(0, LARGO_CORREO) });
}

/** El borrador de la galleta, o `null` si no hay o no tiene la forma esperada. */
export function leerBorrador(valor: string | undefined): BorradorRegistro | null {
  if (!valor) return null;
  try {
    const datos = JSON.parse(valor) as unknown;
    if (datos === null || typeof datos !== "object") return null;
    const { nombre, correo } = datos as Record<string, unknown>;
    if (typeof nombre !== "string" || typeof correo !== "string") return null;
    return { nombre: nombre.slice(0, LARGO_NOMBRE), correo: correo.slice(0, LARGO_CORREO) };
  } catch {
    return null;
  }
}

/** Los segundos que faltan para poder pedir otro reenvío (0 si ya se puede). `valor` es el instante del último, en milisegundos. */
export function segundosParaReenviar(valor: string | undefined, ahora: number = Date.now()): number {
  const ultimo = Number(valor);
  if (!valor || !Number.isFinite(ultimo)) return 0;
  const pasaron = (ahora - ultimo) / 1000;
  if (pasaron < 0) return 0;
  return Math.max(0, Math.ceil(SEGUNDOS_ENTRE_REENVIOS - pasaron));
}

/** El código de error que Better Auth agrega al volver de un enlace que no sirve, si tiene la forma de uno. */
export function codigoDeError(valor: string | null): string | null {
  return valor && /^[A-Za-z_]{1,40}$/.test(valor) ? valor : null;
}
