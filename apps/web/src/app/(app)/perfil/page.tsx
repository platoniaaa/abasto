import { redirect } from "next/navigation";

import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { NotificacionesPush } from "./NotificacionesPush";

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
  const [r, push] = await Promise.all([
    llamarApi<{ categorias: Categoria[] }>("/api/v1/usuarios/yo/correos_opcionales"),
    llamarApi<{ disponible: boolean; simulada: boolean; clave_publica: string | null }>("/api/v1/push/clave"),
  ]);
  return (
    <>
      <h1>Mi perfil</h1>
      {ok && <Aviso variante="exito">Guardamos tus correos.</Aviso>}
      {error && <Aviso variante="error">{error}</Aviso>}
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
    </>
  );
}
