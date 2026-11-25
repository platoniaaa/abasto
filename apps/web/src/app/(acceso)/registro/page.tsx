import { cookies, headers } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { BotonesProveedor } from "../../../componentes/acceso/BotonesProveedor";
import { llamarAuth } from "../../../lib/auth/manejador";
import { valorPlanInteres } from "../../../lib/plan_interes";
import { COOKIE_PLAN_INTERES, NOMBRE_PLAN, planElegido } from "../../../lib/planes";

async function crear(datos: FormData) {
  "use server";
  const correo = String(datos.get("correo") ?? "").trim().toLowerCase();
  const plan = planElegido(String(datos.get("plan") ?? ""));
  const cabeceras = new Headers(await headers());
  cabeceras.delete("cookie");
  const respuesta = await llamarAuth("/sign-up/email", {
    cuerpo: { name: String(datos.get("nombre") ?? ""), email: correo, password: String(datos.get("clave") ?? ""), acepta_terminos: datos.get("terminos") === "si", callbackURL: "/entrar?verificado=1" },
    cabeceras,
  });
  if (!respuesta.ok) {
    const cuerpo = (await respuesta.json().catch(() => null)) as { error?: { mensaje?: string; campos?: { mensaje: string }[] } } | null;
    const mensaje = cuerpo?.error?.campos?.[0]?.mensaje ?? cuerpo?.error?.mensaje ?? "No pudimos crear tu cuenta. Revisa los datos.";
    redirect(`/registro?error=${encodeURIComponent(mensaje)}${plan ? `&plan=${plan}` : ""}`);
  }
  const galletas = await cookies();
  // Quien llegó desde "Hablemos" del plan Pago: crear-empresa se lo recuerda.
  // TODO(definitiva): registrar la solicitud de paso a Pago (entidad solicitud_plan_pago, 01) en vez de solo recordarla en el navegador.
  if (plan) galletas.set(COOKIE_PLAN_INTERES, valorPlanInteres(plan, correo), { httpOnly: true, sameSite: "lax", maxAge: 7 * 24 * 3600, path: "/" });
  else galletas.delete(COOKIE_PLAN_INTERES); // el que hubiera lo eligió otra persona, o esta cambió de idea
  galletas.set("abasto_correo_pendiente", correo, { httpOnly: true, sameSite: "lax", maxAge: 3600, path: "/" });
  redirect("/verificar-correo");
}

export default async function CrearCuenta({ searchParams }: { searchParams: Promise<{ error?: string; plan?: string; correo?: string }> }) {
  const { error, plan: planUrl, correo } = await searchParams;
  const plan = planElegido(planUrl);
  return (
    <>
      <h1>Crea tu cuenta</h1>
      <p className="sec">{correo ? "Con tu cuenta te unes a la empresa que te invitó." : "Después registras tu empresa y Abastín te ayuda a dejarla lista."}</p>
      {plan && (
        <div className="aviso info" role="status">
          <p>
            Te interesa el plan {NOMBRE_PLAN[plan]}. Tu empresa parte con la prueba de 30 días con todo, y conversamos el plan sin que pierdas nada de lo que
            cargues.
          </p>
        </div>
      )}
      <BotonesProveedor registro />
      <form className="form-col" action={crear}>
        {plan && <input type="hidden" name="plan" value={plan} />}
        <div className="campo">
          <label htmlFor="nombre">Tu nombre</label>
          <input id="nombre" name="nombre" type="text" autoComplete="name" required maxLength={80} />
        </div>
        <div className="campo">
          <label htmlFor="correo">Correo</label>
          <input id="correo" name="correo" type="email" autoComplete="email" required defaultValue={correo ?? ""} />
        </div>
        <div className="campo">
          <label htmlFor="clave">Contraseña</label>
          <input id="clave" name="clave" type="password" autoComplete="new-password" required minLength={8} />
        </div>
        <label className="check">
          <input type="checkbox" name="terminos" value="si" required />
          <span>
            Acepto los <Link href="/terminos" target="_blank">términos de servicio</Link> y la <Link href="/privacidad" target="_blank">política de privacidad</Link>
          </span>
        </label>
        {error && (
          <div className="error-campo" role="alert">
            {error}
          </div>
        )}
        <button className="btn" type="submit">
          Crear cuenta
        </button>
        <p className="sin-margen">
          ¿Ya tienes cuenta? <Link href="/entrar">Entrar</Link>
        </p>
      </form>
    </>
  );
}
