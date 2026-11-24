import { randomUUID } from "node:crypto";

import Link from "next/link";
import { redirect } from "next/navigation";

import { CamposIdentidad } from "../../../../componentes/datos/CamposIdentidad";
import { Descargar } from "../../../../componentes/datos/Descargar";
import { llamarApi } from "../../../../lib/api";
import { confirmarIdentidad } from "../../../../lib/auth/confirmar";
import { sesionActual } from "../../../../lib/auth/sesion";
import type { Eliminacion } from "../../../../lib/eliminacion";
import { fechaHora } from "../../../../lib/plataforma";
import { puedo } from "../../../../lib/rol";

const RUTA = "/configuracion/datos";

function conError(mensaje: string): never {
  redirect(`${RUTA}?error=${encodeURIComponent(mensaje)}`);
}

/** Pide el borrado de la empresa (01 RF-PLAT-081.CA2): la API compara el nombre y exige la reautenticación. */
async function pedirBorrado(revision: number, datos: FormData) {
  "use server";
  const error = await confirmarIdentidad(datos);
  if (error !== null) conError(error);
  const r = await llamarApi<Eliminacion>("/api/v1/empresa/solicitar_eliminacion", {
    metodo: "POST",
    revision,
    idempotencia: randomUUID(),
    cuerpo: { confirmacion_nombre: String(datos.get("confirmacion_nombre") ?? "") },
  });
  if (!r.ok) conError(r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
  redirect("/empresa-por-eliminar");
}

/** Descargar los datos y eliminar la empresa (01 RF-PLAT-081; 06 RF-SEG-032). Solo el Administrador. */
export default async function DatosDeLaEmpresa({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  if (!(await puedo("empresa.borrado_pedir"))) return <p>Solo un Administrador de tu empresa puede descargar o eliminar sus datos.</p>;
  const [sesion, r] = await Promise.all([sesionActual(), llamarApi<Eliminacion>("/api/v1/empresa/eliminacion")]);
  if (!r.ok) return <div className="aviso error" role="alert"><p>{r.error.mensaje}</p></div>;
  const e = r.datos;
  const segundaClave = sesion?.segundaClave ?? false;
  return (
    <>
      <p className="sec">
        <Link href="/configuracion">Configuración</Link> ›
      </p>
      <h1>Datos de la empresa y borrado</h1>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      <Descargar segundaClave={segundaClave} volver={RUTA} />
      <section className="tarjeta" aria-labelledby="t-eliminar">
        <h2 id="t-eliminar">Eliminar empresa</h2>
        <p>
          Se borrarán todos los datos de <strong>{e.nombre_fantasia}</strong>: productos, ventas, stock, proveedores, órdenes de compra,
          cálculos, conversaciones con Abastín y las cuentas de los usuarios que solo pertenecen a esta empresa. Tienes {e.gracia_dias} días
          para arrepentirte; después no se puede deshacer.
        </p>
        <p>
          Si lo pides ahora, ocurriría el <strong>{fechaHora(e.fecha_si_se_pide_ahora)}</strong>. Hasta entonces nadie de la empresa podrá
          usar Abasto. Las copias de respaldo con esos datos vencen solas a más tardar {e.respaldo_dias} días después del borrado.
        </p>
        <form className="form-grid" action={pedirBorrado.bind(null, e.revision)}>
          <div className="campo">
            <label htmlFor="confirmacion_nombre">Escribe el nombre de la empresa tal como aparece: {e.nombre_fantasia}</label>
            <input id="confirmacion_nombre" name="confirmacion_nombre" type="text" required maxLength={80} autoComplete="off" />
          </div>
          <CamposIdentidad id="eliminar" segundaClave={segundaClave} />
          <div>
            <button className="btn peligro" type="submit">
              Programar el borrado de la empresa
            </button>
          </div>
        </form>
      </section>
    </>
  );
}
