import { randomUUID } from "node:crypto";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { copiarCookies, llamarAuth } from "../../../lib/auth/manejador";
import { sesionActual } from "../../../lib/auth/sesion";
import type { SesionApi } from "../../../lib/entrada";

function conError(mensaje: string): never {
  redirect(`/crear-empresa?error=${encodeURIComponent(mensaje)}`);
}

async function registrar(datos: FormData) {
  "use server";
  const sesion = await llamarApi<SesionApi>("/api/v1/sesion");
  if (!sesion.ok) redirect("/entrar");
  if (sesion.datos.terminos_pendientes) {
    const terminos = await llamarApi("/api/v1/usuarios/yo/aceptar_terminos", {
      metodo: "POST",
      cuerpo: { terminos_version: sesion.datos.terminos_version_vigente },
      idempotencia: randomUUID(),
    });
    if (!terminos.ok) conError(terminos.error.mensaje);
  }
  const empresa = await llamarApi<{ id: string }>("/api/v1/registro", {
    metodo: "POST",
    cuerpo: { nombre_fantasia: String(datos.get("empresa") ?? "") },
    idempotencia: randomUUID(),
  });
  if (!empresa.ok) conError(empresa.error.campos?.[0]?.mensaje ?? empresa.error.mensaje);
  const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: empresa.datos.id }, cabeceras: new Headers(await headers()) });
  if (!activa.ok) conError("Tu empresa quedó creada, pero no pudimos abrirla. Vuelve a entrar.");
  copiarCookies(activa, await cookies());
  redirect("/arranque");
}

export default async function CrearEmpresa({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (sesion.empresaActivaId) redirect("/inicio");
  const { error } = await searchParams;
  return (
    <>
      <h1>Registra tu empresa</h1>
      <p className="sec">Hola, {sesion.nombre}. Parte con el plan Gratis; el resto de los datos los vemos con Abastin.</p>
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
