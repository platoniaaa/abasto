"use client";

import { useActionState } from "react";

import { type EstadoInvitacion, invitarEquipoWhatsapp } from "./acciones_canales";

const INICIAL: EstadoInvitacion = {};

/** El Administrador invita por correo a quienes aprueban y no tienen WhatsApp conectado. */
export function InvitarWhatsapp({ faltan }: { faltan: number }) {
  const [estado, invitar, invitando] = useActionState(invitarEquipoWhatsapp, INICIAL);
  return (
    <form className="form-col mt" action={invitar}>
      <p className="sec sin-margen">
        {faltan === 0
          ? "Todas las personas que aprueban ya tienen WhatsApp conectado."
          : `${faltan} ${faltan === 1 ? "persona que aprueba no tiene" : "personas que aprueban no tienen"} WhatsApp conectado. Les mando un correo con el enlace para conectarlo ellas mismas.`}
      </p>
      <button className="btn sec2" type="submit" disabled={invitando || faltan === 0}>
        Invitar a mi equipo a conectar su WhatsApp
      </button>
      {estado.mensaje && (
        <div className="aviso exito" role="status">
          {estado.mensaje}
        </div>
      )}
      {estado.error && (
        <div className="aviso error" role="alert">
          {estado.error}
        </div>
      )}
    </form>
  );
}
