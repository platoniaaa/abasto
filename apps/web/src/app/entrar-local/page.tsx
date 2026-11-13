import "../maqueta.css";

import { readFile } from "node:fs/promises";
import path from "node:path";

import { cookies, headers } from "next/headers";
import { notFound, redirect } from "next/navigation";

import { copiarCookies, llamarAuth } from "../../lib/auth/manejador";

type Cuenta = { empresa: string; empresa_id: string | null; correo: string; contrasena: string };

const esLocal = () => process.env.ABASTO_AMBIENTE === "local";

/** Las cuentas de la siembra local. El archivo está fuera de git y la contraseña nunca llega al navegador. */
async function cuentas(): Promise<Cuenta[]> {
  try {
    const texto = await readFile(path.join(process.cwd(), "../../.local/credenciales_prueba.json"), "utf-8");
    return Object.values(JSON.parse(texto) as Record<string, Cuenta>);
  } catch {
    return [];
  }
}

async function entrar(datos: FormData) {
  "use server";
  if (!esLocal()) notFound();
  const cuenta = (await cuentas()).find((c) => c.correo === datos.get("correo"));
  if (!cuenta) notFound();
  // Es un ingreso real de Better Auth, con su tasa: la API recibe el mismo token y aplica la misma RLS que en cualquier ambiente.
  const cabeceras = new Headers(await headers());
  cabeceras.delete("cookie");
  const ingreso = await llamarAuth("/sign-in/email", { cuerpo: { email: cuenta.correo, password: cuenta.contrasena }, cabeceras });
  if (!ingreso.ok) throw new Error(`No se pudo entrar a la cuenta de prueba (${ingreso.status}). Corre de nuevo la siembra.`);
  cabeceras.set("cookie", ingreso.headers.getSetCookie().map((c) => c.split(";")[0]).join("; "));
  if (cuenta.empresa_id === null) {
    // La cuenta del fundador (infra/seeds/fundador_local.py): no pertenece a empresas, entra al panel.
    copiarCookies(ingreso, await cookies());
    redirect("/plataforma");
  }
  const activa = await llamarAuth("/organization/set-active", { cuerpo: { organizationId: cuenta.empresa_id }, cabeceras });
  if (!activa.ok) throw new Error(`No se pudo activar la empresa de prueba (${activa.status}).`);
  const galletas = await cookies();
  copiarCookies(ingreso, galletas);
  copiarCookies(activa, galletas);
  redirect("/inicio");
}

export default async function EntrarLocal() {
  if (!esLocal()) notFound();
  const lista = await cuentas();
  return (
    <div className="login-fondo">
      <div className="login">
        {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
        <img className="login-logo" src="/marca/abasto-logo-horizontal-petroleo.png" alt="abasto" width={720} height={152} />
        <div className="tarjeta">
          <h1>Entrada de prueba</h1>
          <p className="sec">
            <strong>Solo ambiente local.</strong> Esta pantalla no existe en otros ambientes.
          </p>
          {lista.length === 0 && <p>No hay cuentas. Corre la siembra: uv run --env-file .env python -m infra.seeds.prototipo</p>}
          <div className="form-col">
            {lista.map((c) => (
              <form key={c.correo} action={entrar}>
                <input type="hidden" name="correo" value={c.correo} />
                <button className="btn" type="submit">
                  Entrar a {c.empresa}
                </button>
              </form>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
