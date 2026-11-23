// La invitación que la persona abrió antes de tener sesión: al entrar o crear su cuenta vuelve a esa página para unirse.
// Se guarda en una cookie HttpOnly para que el token no viaje en más URLs que la del correo.
export const COOKIE_INVITACION = "abasto_invitacion";

/** La página de la invitación pendiente, si hay una. */
export function destinoDeInvitacion(token: string | undefined): string | null {
  return token && /^[A-Za-z0-9_-]+$/.test(token) ? `/invitacion/${token}` : null;
}
