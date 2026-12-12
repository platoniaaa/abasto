import "server-only";

import { headers } from "next/headers";

import { obtenerAuth } from "./servidor";

/** La sesión de quien hace la petición, lista para las pantallas. Sin token: el token para la API no sale del servidor (RF-ARQ-005.CA2). */
export type SesionWeb = {
  authUserId: string;
  sesionId: string;
  correo: string;
  nombre: string;
  correoVerificado: boolean;
  empresaActivaId: string | null;
  esSuperAdmin: boolean;
  /** La segunda clave (2FA) está activa (B10). */
  segundaClave: boolean;
  /** Esta sesión verificó el código de la segunda clave (al entrar con correo, o después en `/entrar/segunda-clave`). */
  segundoFactorVerificado?: boolean;
};

export async function sesionActual(): Promise<SesionWeb | null> {
  const { auth } = obtenerAuth();
  const datos = await auth.api.getSession({ headers: await headers() });
  if (!datos) return null;
  const { user, session } = datos;
  return {
    authUserId: user.id,
    sesionId: session.id,
    correo: user.email,
    nombre: user.name,
    correoVerificado: user.emailVerified,
    empresaActivaId: (session as { activeOrganizationId?: string | null }).activeOrganizationId ?? null,
    esSuperAdmin: (user as { role?: string | null }).role === "admin",
    segundaClave: (user as { twoFactorEnabled?: boolean | null }).twoFactorEnabled === true,
    segundoFactorVerificado: Boolean((session as { segundo_factor_verificado_en?: Date | string | null }).segundo_factor_verificado_en),
  };
}
