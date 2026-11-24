import { randomUUID } from "node:crypto";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { copiarCookies, llamarAuth } from "../../../lib/auth/manejador";
import { sesionActual } from "../../../lib/auth/sesion";
import { RUTA_ACEPTAR_TERMINOS, type SesionApi, cookieDe, llamarApiConCookie } from "../../../lib/entrada";
import { COOKIE_PLAN_INTERES, NOMBRE_PLAN, planElegido } from "../../../lib/planes";

function conError(mensaje: string): never {
  redirect(`/crear-empresa?error=${encodeURIComponent(mensaje)}`);
}

async function registrar(datos: FormData) {
  "use server";
  const sesion = await llamarApi<SesionApi>("/api/v1/sesion");
  if (!sesion.ok) redirect("/entrar");
  // Quien entró con Google o Microsoft acepta los términos en su pantalla, explícitamente (01 RF-PLAT-002.CA1).
  if (sesion.datos.terminos_pendientes) redirect(RUTA_ACEPTAR_TERMINOS);
  const empresa = await llamarApi<{ id: string }>("/api/v1/registro", {
    metodo: "POST",
    cuerpo: { nombre_fantasia: String(datos.get("empresa") ?? "") },
    idempotencia: randomUUID(),
  });
  if (!empresa.ok) conError(empresa.error.campos?.[0]?.mensaje ?? empresa.error.mensaje);
  const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: empresa.datos.id }, cabeceras: new Headers(await headers()) });
  if (!activa.ok) conError("Tu empresa quedó creada, pero no pudimos abrirla. Vuelve a entrar.");
  const galletas = await cookies();
  copiarCookies(activa, galletas);
  const elegido = planElegido(galletas.get(COOKIE_PLAN_INTERES)?.value);
  if (elegido) {
    // La portada con ?plan=… deja la solicitud real de 01 RF-PLAT-070, con el contacto de quien se registra.
    const cookie = [cookieDe(activa), (await headers()).get("cookie") ?? ""].filter(Boolean).join("; ");
    const solicitud = await llamarApiConCookie(cookie, "/api/v1/solicitudes_plan_pago", {
      metodo: "POST",
      idempotencia: randomUUID(),
      cuerpo: { contacto_nombre: sesion.datos.usuario.nombre || "Administrador", contacto_correo: sesion.datos.usuario.correo, plan_codigo: elegido },
    });
    if (solicitud.ok) galletas.delete(COOKIE_PLAN_INTERES);
  }
  redirect("/arranque");
}

export default async function CrearEmpresa({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (sesion.esSuperAdmin) redirect("/plataforma");
  if (sesion.empresaActivaId) redirect("/inicio");
  const estado = await llamarApi<SesionApi>("/api/v1/sesion");
  if (estado.ok && estado.datos.terminos_pendientes) redirect(RUTA_ACEPTAR_TERMINOS);
  // Su empresa activa se eliminó y pertenece a otra: se le abre esa, no el registro de una nueva.
  if (estado.ok && estado.datos.empresas.length > 0) redirect("/entrar/continuar");
  const { error } = await searchParams;
  const elegido = planElegido((await cookies()).get(COOKIE_PLAN_INTERES)?.value);
  return (
    <>
      <h1>Registra tu empresa</h1>
      <p className="sec">Hola, {sesion.nombre}. Partes con la prueba de 30 días con todo; el resto de los datos los vemos con Abastín.</p>
      {elegido && (
        <div className="aviso info" role="status">
          <p>Al crear tu empresa te dejamos pedido el plan {NOMBRE_PLAN[elegido]}. Partes con la prueba y, cuando lo conversemos, pasas al plan con todos tus datos.</p>
        </div>
      )}
      <form className="form-col" action={registrar}>
        <div className="campo">
          <label htmlFor="empresa">Nombre de tu empresa</label>
          <input id="empresa" name="empresa" type="text" required minLength={2} maxLength={80} />
        </div>
        {error && (
          <div className="error-campo" role="alert">
            {error}
          </div>
        )}
        <button className="btn" type="submit">
          Crear empresa
        </button>
      </form>
    </>
  );
}
