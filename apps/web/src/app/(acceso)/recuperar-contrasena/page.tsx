import { redirect } from "next/navigation";

/** La dirección que llevan los correos de cuenta, también los ya enviados («ya tienes cuenta», bloqueo, contraseña cambiada). */
export default function RecuperarContrasena() {
  redirect("/recuperar");
}
