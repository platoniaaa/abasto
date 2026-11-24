"use client";

import { useEffect } from "react";

import { AVISO_OTRO_CORREO } from "../../lib/aviso_invitacion";

/** Se ve una vez, al entrar: no dice de qué empresa ni para qué correo era. Deja la dirección limpia para que recargar no lo repita. */
export function AvisoInvitacion({ aviso }: { aviso: string | undefined }) {
  const mostrar = aviso === AVISO_OTRO_CORREO;
  useEffect(() => {
    if (!mostrar) return;
    const direccion = new URL(window.location.href);
    direccion.searchParams.delete("aviso");
    window.history.replaceState(null, "", direccion);
  }, [mostrar]);
  if (!mostrar) return null;
  return (
    <div className="aviso info mb" role="status">
      <p>La invitación que abriste es para otro correo. Seguiste con tu cuenta.</p>
    </div>
  );
}
