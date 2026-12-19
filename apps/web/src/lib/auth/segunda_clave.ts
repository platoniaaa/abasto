// Segunda clave (2FA, TOTP) para los dueños (Administradores) y para el panel /plataforma (B10).
// `ABASTO_2FA_OBLIGATORIA`: `si` o `no`. Vacía vale `no` en todos los ambientes: desde el 28-11-2026 la segunda clave es
// voluntaria (decisión del fundador). La API (`config.py`) usa el mismo valor por defecto; con `si`, se exige en las dos.

type Entorno = Record<string, string | undefined>;

export const RUTA_SEGUNDA_CLAVE = "/segunda-clave";
export const RUTA_CODIGO_AL_ENTRAR = "/entrar/segunda-clave";

export function segundaClaveObligatoria(entorno: Entorno = process.env): boolean {
  const valor = entorno.ABASTO_2FA_OBLIGATORIA?.trim().toLowerCase();
  if (valor === "si") return true;
  if (valor === "no") return false;
  if (valor) throw new Error("ABASTO_2FA_OBLIGATORIA debe valer si o no");
  return false;
}

/** Quién tiene que tener la segunda clave activa: el super-admin (panel y soporte) y el Administrador (`puede("soporte.autorizar")`). */
export function debeActivarSegundaClave(
  persona: { esSuperAdmin: boolean; segundaClave: boolean; esAdministrador?: boolean },
  entorno: Entorno = process.env,
): boolean {
  if (persona.segundaClave || !segundaClaveObligatoria(entorno)) return false;
  return persona.esSuperAdmin || persona.esAdministrador === true;
}

/** Ruta donde una sesión ya abierta escribe el código de su segunda clave (la misma del segundo paso del ingreso). */
export const RUTA_CODIGO_DE_SESION = "/entrar/segunda-clave";

/**
 * Si esta sesión todavía debe el código: la persona activó la segunda clave y la sesión no lo verificó. Pasa al entrar con Google o
 * Microsoft, porque el plugin de Better Auth solo pide el código en el ingreso con correo (revisión 12-12-2026 #12). Sin el dato
 * (`undefined`, una sesión armada a mano en una prueba) no se exige.
 */
export function debeCodigoDeSesion(persona: { segundaClave: boolean; segundoFactorVerificado?: boolean }): boolean {
  return persona.segundaClave && persona.segundoFactorVerificado === false;
}

/** El código de 6 dígitos sin espacios; un código de respaldo (letras, números y guiones); o `null` si no parece ninguno. */
export function limpiarCodigo(texto: string): { tipo: "totp" | "respaldo"; codigo: string } | null {
  const limpio = texto.replace(/\s+/g, "");
  if (/^\d{6}$/.test(limpio)) return { tipo: "totp", codigo: limpio };
  if (/^[A-Za-z0-9-]{8,24}$/.test(limpio)) return { tipo: "respaldo", codigo: limpio };
  return null;
}

/** El secreto en base32 del `otpauth://` (para escribirlo a mano en la app), en grupos de 4. */
export function secretoDeUri(uri: string): string | null {
  try {
    const secreto = new URL(uri).searchParams.get("secret");
    return secreto ? (secreto.match(/.{1,4}/g) ?? []).join(" ") : null;
  } catch {
    return null;
  }
}
