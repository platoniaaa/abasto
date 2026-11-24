import Link from "next/link";
import { redirect } from "next/navigation";

import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { CLAVES_AUTH } from "../../../lib/auth/claves_auth.generado";
import { tieneContrasena } from "../../../lib/auth/cuenta_propia";
import { sesionActual } from "../../../lib/auth/sesion";
import { CORREO_PRIVACIDAD } from "../../../legal/modelo";
import { CambiarContrasena, CambiarNombre, EliminarCuenta } from "./FormulariosCuenta";
import { NotificacionesPush } from "./NotificacionesPush";

type Cuenta = { usuario: { nombre: string | null; correo: string; revision: number; es_super_admin: boolean } };
type Categoria = { codigo: string; nombre: string; activo: boolean };

/** Guarda las casillas: una categoría sin marcar queda apagada. Los correos esenciales no se pueden apagar. */
async function guardar(datos: FormData) {
  "use server";
  const actual = await llamarApi<{ categorias: Categoria[] }>("/api/v1/usuarios/yo/correos_opcionales");
  if (!actual.ok) redirect(`/perfil?error=${encodeURIComponent(actual.error.mensaje)}`);
  const marcadas = new Set(datos.getAll("categoria").map(String));
  const categorias = Object.fromEntries(actual.datos.categorias.map((c) => [c.codigo, marcadas.has(c.codigo)]));
  const r = await llamarApi("/api/v1/usuarios/yo/correos_opcionales", { metodo: "POST", cuerpo: { categorias } });
  redirect(r.ok ? "/perfil?ok=1" : `/perfil?error=${encodeURIComponent(r.error.mensaje)}`);
}

export default async function Perfil({ searchParams }: { searchParams: Promise<{ ok?: string; error?: string }> }) {
  const { ok, error } = await searchParams;
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  const [cuenta, conContrasena, r, push] = await Promise.all([
    llamarApi<Cuenta>("/api/v1/sesion"),
    tieneContrasena(sesion.authUserId),
    llamarApi<{ categorias: Categoria[] }>("/api/v1/usuarios/yo/correos_opcionales"),
    llamarApi<{ disponible: boolean; simulada: boolean; clave_publica: string | null }>("/api/v1/push/clave"),
  ]);
  return (
    <>
      <h1>Mi perfil</h1>
      {ok && <Aviso variante="exito">Guardamos tus correos.</Aviso>}
      {error && <Aviso variante="error">{error}</Aviso>}
      {cuenta.ok ? (
        <CambiarNombre nombre={cuenta.datos.usuario.nombre ?? ""} revision={cuenta.datos.usuario.revision} />
      ) : (
        <Aviso variante="error">{cuenta.error.mensaje}</Aviso>
      )}
      <section className="tarjeta mt" aria-labelledby="t-correo">
        <h2 id="t-correo">Tu correo</h2>
        <p>{sesion.correo}</p>
        <p className="sec">Para cambiar tu correo escríbenos a {CORREO_PRIVACIDAD}.</p>
      </section>
      {conContrasena && <CambiarContrasena largoMinimo={CLAVES_AUTH.contrasena_largo_min} segundaClave={sesion.segundaClave} />}
      <section className="tarjeta mt" aria-labelledby="t-avisos">
        <h2 id="t-avisos">Avisos</h2>
        <p className="sin-margen">
          <Link href="/avisos">Ver mis avisos</Link> · <Link href="/perfil/avisos">Elegir qué avisos llegan por correo</Link>
        </p>
      </section>
      {push.ok && <NotificacionesPush disponible={push.datos.disponible} simulada={push.datos.simulada} clavePublica={push.datos.clave_publica} />}
      <form className="tarjeta mt" action={guardar}>
        <h2>Correos opcionales</h2>
        <p className="sec">Los correos de tu cuenta, seguridad, pagos, prueba y órdenes siempre llegan.</p>
        {r.ok ? (
          r.datos.categorias.map((c) => (
            <div className="campo" key={c.codigo}>
              <label>
                <input type="checkbox" name="categoria" value={c.codigo} defaultChecked={c.activo} /> {c.nombre}
              </label>
            </div>
          ))
        ) : (
          <Aviso variante="error">{r.error.mensaje}</Aviso>
        )}
        <button className="btn" type="submit">
          Guardar
        </button>
      </form>
      {cuenta.ok && !cuenta.datos.usuario.es_super_admin && (
        <EliminarCuenta
          metodo={sesion.segundaClave ? "codigo" : conContrasena ? "contrasena" : "proveedor"}
          minutos={CLAVES_AUTH.reautenticacion_vigencia_minutos}
        />
      )}
    </>
  );
}
