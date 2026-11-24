import { randomUUID } from "node:crypto";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { llamarApi, llamarApiPublica } from "../../../lib/api";
import { obtenerAuth } from "../../../lib/auth/servidor";
import { type SesionWeb, sesionActual } from "../../../lib/auth/sesion";
import { RUTA_ACEPTAR_TERMINOS, type SesionApi } from "../../../lib/entrada";
import { COOKIE_INVITACION, destinoDeInvitacion } from "../../../lib/invitacion";
import { COOKIE_PLAN_INTERES, NOMBRE_PLAN, planElegido } from "../../../lib/planes";
import { salir } from "../../(app)/acciones";
import { registrar } from "./acciones";
import { Bienvenida } from "./Bienvenida";

/**
 * La página de la invitación que la persona abrió antes de entrar, solo si sigue vigente y es para su correo verificado.
 * TODO(definitiva): listar sus invitaciones con `GET /api/v1/usuarios/yo/invitaciones` (01 RF-PLAT-010.CA1; plan de B1, T16-3); hoy no
 * existe esa ruta y, sin el enlace, Abastín le pide abrirlo desde su correo.
 */
async function invitacionAbierta(token: string | undefined, sesion: SesionWeb): Promise<string | null> {
  const destino = destinoDeInvitacion(token);
  if (!destino || !sesion.correoVerificado) return null;
  try {
    const r = await fetch(`${obtenerAuth().config.urlApi}/api/v1/invitaciones/consultar`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ token }),
      cache: "no-store",
    });
    const correo = r.ok ? ((await r.json()) as { correo?: string }).correo : undefined;
    return correo?.toLowerCase() === sesion.correo.toLowerCase() ? destino : null;
  } catch {
    return null;
  }
}

export default async function CrearEmpresa() {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (sesion.esSuperAdmin) redirect("/plataforma");
  if (sesion.empresaActivaId) redirect("/inicio");
  const estado = await llamarApi<SesionApi>("/api/v1/sesion");
  if (estado.ok && estado.datos.terminos_pendientes) redirect(RUTA_ACEPTAR_TERMINOS);
  // Ya pertenece a una empresa, pero esta sesión no la abrió: la ruta de entrada la activa y lleva a Inicio.
  if (estado.ok && estado.datos.empresas.length > 0) redirect("/entrar/continuar");
  const galletas = await cookies();
  const invitacion = await invitacionAbierta(galletas.get(COOKIE_INVITACION)?.value, sesion);
  if (invitacion) redirect(invitacion);
  const publicos = await llamarApiPublica<{ prueba_dias?: number }>("/api/v1/precios");
  const elegido = planElegido(galletas.get(COOKIE_PLAN_INTERES)?.value);
  return (
    <>
      <Bienvenida nombre={sesion.nombre.trim().split(/\s+/)[0] ?? ""} correo={sesion.correo} diasPrueba={publicos?.prueba_dias ?? null} clave={randomUUID()} accion={registrar} />
      {elegido && (
        <div className="aviso info mt" role="status">
          <p>Al crear tu empresa te dejamos pedido el plan {NOMBRE_PLAN[elegido]}. Partes con la prueba y, cuando lo conversemos, pasas al plan con todos tus datos.</p>
        </div>
      )}
      <form action={salir} className="mt">
        <button className="link-boton" type="submit">
          Salir o entrar con otra cuenta
        </button>
      </form>
    </>
  );
}
