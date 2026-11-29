import "./negocio.css";

import { randomUUID } from "node:crypto";

import type { Metadata } from "next";
import { cookies } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { AvisoInvitacion } from "../../../componentes/acceso/AvisoInvitacion";
import { SinRespuesta } from "../../../componentes/acceso/SinRespuesta";
import { MarcoAlta } from "../../../componentes/alta/MarcoAlta";
import { llamarApi } from "../../../lib/api";
import { sesionActual } from "../../../lib/auth/sesion";
import { RUTA_ACEPTAR_TERMINOS, type SesionApi } from "../../../lib/entrada";
import { COOKIE_INVITACION, invitacionDeLaPersona } from "../../../lib/invitacion";
import { PLAZO_AL_ENTRAR_MS, presupuesto } from "../../../lib/plazo";
import { planDeInteres } from "../../../lib/plan_interes";
import { COOKIE_PLAN_INTERES, NOMBRE_PLAN } from "../../../lib/planes";
import { reportarYSeguir } from "../../../lib/reportar";
import { salir } from "../../(app)/acciones";
import { seguirSinUnirme } from "../invitacion/acciones";
import { registrar } from "./acciones";
import { FormularioNegocio } from "./FormularioNegocio";
import { PanelNegocio } from "./PanelNegocio";

export const metadata: Metadata = { title: "Tu negocio" };

// TODO(definitiva): listar las invitaciones de la persona con `GET /api/v1/usuarios/yo/invitaciones` (01 RF-PLAT-010.CA1; plan de B1, T16-3);
// hoy no existe esa ruta y, sin el enlace, la pantalla le pide abrirlo desde su correo.
function Salir({ className = "mt" }: { className?: string }) {
  return (
    <form action={salir} className={className}>
      <button className="link-boton" type="submit">
        Salir o entrar con otra cuenta
      </button>
    </form>
  );
}

/** Segundos de la función en Vercel: cubre `PLAZO_TOTAL_MS`. */
export const maxDuration = 60;

type Busqueda = { aviso?: string; invitacion?: string };

export default async function CrearEmpresa({ searchParams }: { searchParams: Promise<Busqueda> }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (sesion.esSuperAdmin) redirect("/plataforma");
  if (sesion.empresaActivaId) redirect("/inicio");
  const queda = presupuesto();
  const estado = await llamarApi<SesionApi>("/api/v1/sesion", { plazoMs: queda() }).catch(reportarYSeguir);
  if (!estado) {
    return (
      <>
        <SinRespuesta ruta="/crear-empresa" />
        <Salir />
      </>
    );
  }
  if (estado.ok && estado.datos.terminos_pendientes) redirect(RUTA_ACEPTAR_TERMINOS);
  // Ya pertenece a una empresa, pero esta sesión no la abrió (o la que tenía activa se eliminó): la ruta de entrada la activa y lleva a Inicio.
  if (estado.ok && estado.datos.empresas.length > 0) redirect("/entrar/continuar");
  const galletas = await cookies();
  const { aviso, invitacion: alEntrar } = await searchParams;
  const token = galletas.get(COOKIE_INVITACION)?.value;
  // Si al entrar ya se esperó la consulta y falló, no se espera otra vez: la repite «Reintentar».
  const yaFallo = token !== undefined && alEntrar === "sin_revisar";
  const invitacion = yaFallo ? ({ tipo: "sin_respuesta" } as const) : await invitacionDeLaPersona(token, sesion, queda(PLAZO_AL_ENTRAR_MS));
  if (invitacion.tipo === "suya") redirect(invitacion.destino);
  // Sin saber si la invitación es suya no se ofrece crear: la persona decide si reintenta o sigue sin ella.
  if (invitacion.tipo === "sin_respuesta") {
    return (
      <>
        <h1>No pudimos revisar tu invitación</h1>
        <p>Abriste una invitación en este navegador y ahora no la pudimos revisar. Puede ser algo pasajero.</p>
        <div className="form-col">
          <a className="btn" href="/crear-empresa">
            Reintentar
          </a>
          <form action={seguirSinUnirme}>
            <button className="link-boton" type="submit">
              Seguir sin la invitación
            </button>
          </form>
        </div>
        <Salir />
      </>
    );
  }
  const elegido = planDeInteres(galletas.get(COOKIE_PLAN_INTERES)?.value, sesion.correo);
  return (
    <MarcoAlta paso={2} panel={<PanelNegocio nombre={sesion.nombre.trim().split(/\s+/)[0] ?? ""} />}>
      <AvisoInvitacion aviso={aviso} />
      <h1 className="negocio__titulo">Registra tu empresa</h1>
      <FormularioNegocio clave={randomUUID()} accion={registrar} plan={elegido ? NOMBRE_PLAN[elegido] : null} />
      {/* Las salidas de siempre, sin competir con el formulario: quien no va a crear una empresa no queda encerrado aquí. */}
      <div className="negocio-pie">
        <details className="negocio-pie__invitacion">
          <summary>¿Te invitaron a una empresa?</summary>
          <p>
            Abre el enlace que viene en el correo de la invitación. Entraste como {sesion.correo}: si la invitación llegó a un correo distinto, entra con ese.
          </p>
        </details>
        <Salir className="negocio-pie__salir" />
        <p className="negocio-pie__baja">
          ¿No vas a usar Abasto? <Link href="/eliminar-cuenta">Elimina tu cuenta</Link>
        </p>
      </div>
    </MarcoAlta>
  );
}
