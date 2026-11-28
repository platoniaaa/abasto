import { randomUUID } from "node:crypto";
// TODO(definitiva): T17 parte esta pantalla en /configuracion/empresa, /sucursales y /usuarios con lib/pantallas y reautenticación al invitar Administrador.

import Link from "next/link";
import { redirect } from "next/navigation";

import { llamarApi } from "../../../lib/api";
import { enlaceDeInvitacionLocal } from "../../../lib/buzon_local";
import { esRolAdministrador, rolConSucursales } from "../../../lib/permisos";
import { puedo } from "../../../lib/rol";
import { PasoWhatsapp } from "../abastin/PasoWhatsapp";

type Empresa = { revision: number; nombre_fantasia: string; razon_social: string | null; rut: string | null; rubro: string | null };
type Sucursal = { id: string; codigo: string; nombre: string; activa: boolean; vende_al_publico: boolean; rol: string };
type Sucursales = { datos: Sucursal[]; uso_sucursales: number | null; limite_sucursales: number | null };
type Membresia = { id: string; revision: number; usuario: { nombre: string | null; correo: string }; rol: string; estado: string };
type Invitacion = { id: string; correo: string; rol: string; estado: string };

const ROLES: Record<string, string> = { administrador: "Administrador", comprador: "Comprador", encargado_sucursal: "Encargado de sucursal" };

function volver(error?: string, ok?: string): never {
  const q = error ? `?error=${encodeURIComponent(error)}` : ok ? `?ok=${encodeURIComponent(ok)}` : "";
  redirect(`/configuracion${q}`);
}

async function guardarEmpresa(revision: number, datos: FormData) {
  "use server";
  const texto = (n: string) => String(datos.get(n) ?? "").trim() || null;
  const r = await llamarApi("/api/v1/empresa", {
    metodo: "PATCH",
    revision,
    cuerpo: { nombre_fantasia: texto("nombre_fantasia"), razon_social: texto("razon_social"), rut: texto("rut"), rubro: texto("rubro") },
  });
  if (!r.ok) volver(r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
  volver(undefined, "Guardé los datos de la empresa.");
}

async function crearSucursal(datos: FormData) {
  "use server";
  const nombre = String(datos.get("nombre") ?? "").trim();
  const codigo = nombre.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  // B8: con el plan Pago, una de las sucursales puede ser la bodega central (no vende al público).
  const bodega = datos.get("rol") === "bodega_central";
  const cuerpo = bodega ? { codigo, nombre, rol: "bodega_central", vende_al_publico: false } : { codigo, nombre };
  const r = await llamarApi("/api/v1/sucursales", { metodo: "POST", cuerpo, idempotencia: randomUUID() });
  if (!r.ok) volver(r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
  volver(undefined, "Sucursal creada.");
}

async function invitar(datos: FormData) {
  "use server";
  const r = await llamarApi("/api/v1/invitaciones", {
    metodo: "POST",
    cuerpo: {
      correo: String(datos.get("correo") ?? "").trim(),
      rol: String(datos.get("funcion")),
      // El Encargado necesita al menos una sucursal (01 RF-PLAT-030); los demás roles ven todas.
      sucursal_ids: rolConSucursales(String(datos.get("funcion"))) ? datos.getAll("sucursal").map(String) : [],
    },
    idempotencia: randomUUID(),
  });
  if (!r.ok) volver(r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
  volver(undefined, "Invitación creada.");
}

async function cambiarRol(id: string, revision: number, datos: FormData) {
  "use server";
  const rol = String(datos.get("rol"));
  // Cambiar entre Comprador y Encargado no pide reautenticación; dar o quitar Administrador sí (T12-3), y eso queda para T17.
  const r = await llamarApi(`/api/v1/membresias/${id}`, {
    metodo: "PATCH",
    revision,
    cuerpo: { rol, sucursal_ids: rolConSucursales(rol) ? datos.getAll("sucursal").map(String) : [] },
  });
  if (!r.ok) volver(r.error.campos?.[0]?.mensaje ?? r.error.mensaje);
  volver(undefined, "Cambié el rol.");
}

export default async function Configuracion({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const [verMotor, verProductos, verDatos] = await Promise.all([puedo("motor.ver"), puedo("productos.ver"), puedo("empresa.borrado_pedir")]);
  const [e, s, m, i] = await Promise.all([
    llamarApi<Empresa>("/api/v1/empresa"),
    llamarApi<Sucursales>("/api/v1/sucursales"),
    llamarApi<{ datos: Membresia[] }>("/api/v1/membresias"),
    llamarApi<{ datos: Invitacion[] }>("/api/v1/invitaciones"),
  ]);
  if (!e.ok) return <div className="aviso error"><p>{e.error.mensaje}</p></div>;
  const empresa = e.datos;
  const pendientes = i.ok ? i.datos.datos.filter((x) => x.estado === "pendiente") : [];
  const enlaces = await Promise.all(pendientes.map((x) => enlaceDeInvitacionLocal(x.correo)));
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Configuración</h1>
          <p className="sec sin-margen"><Link href="/arranque">Volver a la configuración inicial con Abastín</Link> · <Link href="/configuracion/integraciones">Integraciones con tu sistema de ventas</Link>{verDatos && <> · <Link href="/configuracion/datos">Descargar los datos o eliminar la empresa</Link></>}</p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {ok && <div className="aviso exito" role="status"><p>{ok}</p></div>}
      <PasoWhatsapp variante="configuracion" />
      {(verMotor || verProductos) && (
        <section className="tarjeta mb" aria-labelledby="t-calc">
          <h2 id="t-calc">Cálculo de las sugerencias</h2>
          <ul className="lista-limpia">
            {verMotor && <li className="fila-dato"><Link href="/configuracion/politicas">Reglas del cálculo</Link><span className="sec">Excepciones por empresa, segmento, proveedor o producto</span></li>}
            {verProductos && <li className="fila-dato"><Link href="/configuracion/equivalencias">Equivalencias de productos</Link><span className="sec">Códigos que reemplazan a otros</span></li>}
            {verMotor && <li className="fila-dato"><Link href="/configuracion/motor">Configuración del cálculo</Link><span className="sec">Parámetros con versiones y vista previa</span></li>}
            {verMotor && <li className="fila-dato"><Link href="/configuracion/fechas-especiales">Fechas especiales</Link><span className="sec">Meses en que se vende más, para comprar antes</span></li>}
          </ul>
        </section>
      )}
      <section className="tarjeta mb" aria-labelledby="t-emp">
        <h2 id="t-emp">Datos de la empresa</h2>
        <form action={guardarEmpresa.bind(null, empresa.revision)}>
          <div className="form-grid">
            <div className="campo"><label htmlFor="nombre_fantasia">Nombre</label><input id="nombre_fantasia" name="nombre_fantasia" type="text" required defaultValue={empresa.nombre_fantasia} /></div>
            <div className="campo"><label htmlFor="razon_social">Razón social</label><input id="razon_social" name="razon_social" type="text" defaultValue={empresa.razon_social ?? ""} /></div>
            <div className="campo"><label htmlFor="rut">RUT</label><input id="rut" name="rut" type="text" defaultValue={empresa.rut ?? ""} /></div>
            <div className="campo">
              <label htmlFor="rubro">Rubro</label>
              <select id="rubro" name="rubro" defaultValue={empresa.rubro ?? ""}>
                <option value="">Sin definir</option>
                <option value="distribuidora">Distribuidora</option>
                <option value="ferreteria">Ferretería</option>
                <option value="repuestos">Repuestos</option>
                <option value="otro">Otro</option>
              </select>
            </div>
          </div>
          <button className="btn mt" type="submit">Guardar</button>
        </form>
      </section>
      <section className="tarjeta mb" aria-labelledby="t-suc">
        <h2 id="t-suc">Sucursales</h2>
        {s.ok && (
          <>
            {s.datos.limite_sucursales !== null && <p className="sec">Usas {s.datos.uso_sucursales} de {s.datos.limite_sucursales} en tu plan.</p>}
            <ul className="lista-limpia">
              {s.datos.datos.map((x) => (
                <li className="fila-dato" key={x.id}><span>{x.nombre} <span className="cod">{x.codigo}</span>{x.rol === "bodega_central" && <span className="chip neutro"> Bodega central</span>}</span><span className={x.activa ? "chip verde" : "chip gris"}>{x.activa ? "Activa" : "Inactiva"}</span></li>
              ))}
            </ul>
          </>
        )}
        <form action={crearSucursal} className="filtros mt">
          <div className="campo"><label htmlFor="nombre">Nueva sucursal</label><input id="nombre" name="nombre" type="text" required minLength={2} maxLength={80} /></div>
          <div className="campo"><label htmlFor="tipo-suc">Tipo</label><select id="tipo-suc" name="rol" defaultValue="sucursal"><option value="sucursal">Sucursal</option><option value="bodega_central">Bodega central (plan Multisucursal)</option></select></div>
          <button className="btn sec2" type="submit">Agregar</button>
        </form>
      </section>
      <section className="tarjeta" aria-labelledby="t-eq">
        <h2 id="t-eq">Equipo</h2>
        <ul className="lista-limpia">
          {m.ok && m.datos.datos.map((x) => (
            <li className="fila-dato" key={x.id}>
              <span>{x.usuario.nombre ?? x.usuario.correo}<div className="sec">{x.usuario.correo}</div></span>
              {esRolAdministrador(x.rol) || !s.ok ? (
                <span>{ROLES[x.rol] ?? x.rol}</span>
              ) : (
                <form className="acciones-fila" action={cambiarRol.bind(null, x.id, x.revision)}>
                  <label className="oculto-visual" htmlFor={`rol-${x.id}`}>Rol de {x.usuario.correo}</label>
                  <select id={`rol-${x.id}`} name="rol" defaultValue={x.rol}>
                    <option value="comprador">Comprador</option>
                    <option value="encargado_sucursal">Encargado de sucursal</option>
                  </select>
                  {s.datos.datos.filter((y) => y.activa).map((y) => (
                    <label className="check" key={y.id}>
                      <input type="checkbox" name="sucursal" value={y.id} defaultChecked />
                      {y.nombre}
                    </label>
                  ))}
                  <button className="btn sec2 peq" type="submit">Cambiar rol</button>
                </form>
              )}
            </li>
          ))}
          {pendientes.map((x, n) => (
            <li className="fila-dato" key={x.id}>
              <span>
                {x.correo}
                <div className="sec">{ROLES[x.rol] ?? x.rol}</div>
                {enlaces[n] && (
                  <div className="sec">
                    <strong>Solo ambiente local:</strong> <a className="link-local" href={enlaces[n]}>enlace de la invitación</a>
                  </div>
                )}
              </span>
              <span className="chip amarillo">Invitación pendiente</span>
            </li>
          ))}
        </ul>
        <form action={invitar} className="filtros mt">
          <div className="campo"><label htmlFor="correo">Invitar por correo</label><input id="correo" name="correo" type="email" required /></div>
          <div className="campo">
            <label htmlFor="funcion">Rol</label>
            <select id="funcion" name="funcion" defaultValue="comprador">
              <option value="comprador">Comprador</option>
              <option value="encargado_sucursal">Encargado de sucursal</option>
              <option value="administrador">Administrador</option>
            </select>
          </div>
          {s.ok && (
            <fieldset className="campo">
              <legend>Sucursales (solo para Encargado)</legend>
              {s.datos.datos.filter((x) => x.activa).map((x) => (
                <label className="check" key={x.id}>
                  <input type="checkbox" name="sucursal" value={x.id} />
                  {x.nombre}
                </label>
              ))}
            </fieldset>
          )}
          <button className="btn sec2" type="submit">Invitar</button>
        </form>
      </section>
    </>
  );
}
