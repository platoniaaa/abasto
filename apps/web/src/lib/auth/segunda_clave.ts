// Segunda clave (2FA, TOTP) obligatoria para los dueños (Administradores) y para el panel /plataforma (B10).
// `ABASTO_2FA_OBLIGATORIA`: `si` o `no`. Vacía: `si` en pruebas y producción, `no` en local y ci (para no frenar las empresas de
// prueba ni los recorridos existentes; el recorrido de la 2FA la enciende).

type Entorno = Record<string, string | undefined>;

export const RUTA_SEGUNDA_CLAVE = "/segunda-clave";
export const RUTA_CODIGO_AL_ENTRAR = "/entrar/segunda-clave";

export function segundaClaveObligatoria(entorno: Entorno = process.env): boolean {
  const valor = entorno.ABASTO_2FA_OBLIGATORIA?.trim().toLowerCase();
  if (valor === "si") return true;
  if (valor === "no") return false;
  if (valor) throw new Error("ABASTO_2FA_OBLIGATORIA debe valer si o no");
  return entorno.ABASTO_AMBIENTE === "pruebas" || entorno.ABASTO_AMBIENTE === "produccion";
}

/** Quién tiene que tener la segunda clave activa: el super-admin (panel y soporte) y el Administrador (`puede("soporte.autorizar")`). */
export function debeActivarSegundaClave(
  persona: { esSuperAdmin: boolean; segundaClave: boolean; esAdministrador?: boolean },
  entorno: Entorno = process.env,
): boolean {
  if (persona.segundaClave || !segundaClaveObligatoria(entorno)) return false;
  return persona.esSuperAdmin || persona.esAdministrador === true;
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
