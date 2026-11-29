// Adónde sigue la persona al terminar de activar su segunda clave. Quien la activó por su cuenta (desde /perfil) vuelve a su perfil con
// el aviso de éxito; cuando era obligatoria (ABASTO_2FA_OBLIGATORIA=si), sigue a lo que iba a abrir: Inicio o el panel.

export const RUTA_PERFIL_ACTIVA = "/perfil?segunda_clave=activa";

export function destinoTrasActivar(motivo: string): string {
  if (motivo === "plataforma") return "/plataforma";
  if (motivo === "duenos") return "/inicio?segunda_clave=activa";
  return RUTA_PERFIL_ACTIVA;
}
