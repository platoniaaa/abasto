import "./configuracion.css";

import { randomUUID } from "node:crypto";
// TODO(definitiva): T17 parte esta pantalla en /configuracion/empresa, /sucursales y /usuarios con lib/pantallas y reautenticación al invitar Administrador.

import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { CamposIdentidad } from "../../../componentes/datos/CamposIdentidad";
import { llamarApi } from "../../../lib/api";
import { confirmarIdentidad } from "../../../lib/auth/confirmar";
import { sesionActual } from "../../../lib/auth/sesion";
import { enlaceDeInvitacionLocal } from "../../../lib/buzon_local";
import { diaEnSantiago, fecha } from "../../../lib/formato";
import { esRolAdministrador, rolConSucursales } from "../../../lib/permisos";
import { REGIONES, esCodigoRegion } from "../../../lib/regiones";
import { puedo } from "../../../lib/rol";
import { PasoWhatsapp } from "../abastin/PasoWhatsapp";
import type { Valor } from "../arranque/respuestas";
import { AfinarSugerencias } from "./AfinarSugerencias";
import { EncargadoCompras } from "./EncargadoCompras";
import { cambiarEstadoSucursal, cancelarInvitacion, devolverAcceso, editarSucursal, quitarPersona, reenviarInvitacion } from "./acciones_equipo";

type Empresa = { revision: number; nombre_fantasia: string; razon_social: string | null; rut: string | null; rubro: string | null };
type Sucursal = { id: string; revision: number; codigo: string; nombre: string; activa: boolean; vende_al_publico: boolean; rol: string; region_codigo: string | null };
type Sucursales = { datos: Sucursal[]; uso_sucursales: number | null; limite_sucursales: number | null };
type Membresia = { id: string; revision: number; usuario: { nombre: string | null; correo: string }; rol: string; estado: string };
type Invitacion = {
  id: string;
  revision: number;
  correo: string;
  rol: string;
  sucursal_ids: string[];
  estado: string;
  vence_en: string;
  invitada_por: { nombre: string | null } | null;
  correo_estado: string;
};

export const metadata: Metadata = { title: "Configuración" };

const CORREO: Record<string, string> = { enviado: "Correo enviado", pendiente: "Correo por enviar", fallido: "No se pudo enviar el correo" };
const AVISO_BODEGA = "Sin bodega central, la lógica de red se apaga desde el próximo cálculo.";

const ROL_SUCURSAL: Record<string, string> = { sucursal: "Sucursal", bodega_central: "Bodega central" };
const nombreRegion = (codigo: string | null) => (codigo === null ? "Sin región" : esCodigoRegion(codigo) ? REGIONES[codigo] : codigo);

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
  // Invitar a un Administrador pide reautenticación en la API: se confirma antes (revisión 12-12-2026 #5).
  if (esRolAdministrador(String(datos.get("funcion")))) {
    const identidad = await confirmarIdentidad(datos);
    if (identidad !== null) volver(identidad);
  }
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
  const [verMotor, verProductos, verDatos, gestionaUsuarios, gestionaSucursales, editaEmpresa, sesion] = await Promise.all([
    puedo("motor.ver"),
    puedo("productos.ver"),
    puedo("empresa.borrado_pedir"),
    puedo("usuarios.gestionar"),
    puedo("sucursales.gestionar"),
    puedo("empresa.editar"),
    sesionActual(),
  ]);
  const miCorreo = sesion?.correo.toLowerCase() ?? null;
  const segundaClave = sesion?.segundaClave ?? false;
  const [e, s, m, i, arranque] = await Promise.all([
    llamarApi<Empresa>("/api/v1/empresa"),
    llamarApi<Sucursales>("/api/v1/sucursales"),
    llamarApi<{ datos: Membresia[] }>("/api/v1/membresias"),
    // Solo las pendientes: así las aceptadas o vencidas antiguas no las dejan fuera de la página de la API (RF-PLAT-032.CA1).
    llamarApi<{ datos: Invitacion[] }>("/api/v1/invitaciones?estado=pendiente"),
    // Las respuestas del arranque, para «Afinar las sugerencias». Si no llegan, la sección no se muestra: no es indispensable.
    llamarApi<{ respuestas: Record<string, Valor> }>("/api/v1/onboarding").catch(() => null),
  ]);
  if (!e.ok) return <div className="aviso error"><p>{e.error.mensaje}</p></div>;
  const empresa = e.datos;
  const pendientes = i.ok ? i.datos.datos.filter((x) => x.estado === "pendiente") : [];
  const nombreSucursal = new Map((s.ok ? s.datos.datos : []).map((x) => [x.id, x.nombre]));
  const enlaces = await Promise.all(pendientes.map((x) => enlaceDeInvitacionLocal(x.correo)));
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Configuración</h1>
          <ul className="lista-limpia config-atajos">
            {arranque?.ok && <li><a href="#afinar">Afinar las sugerencias</a></li>}
            <li><Link href="/configuracion/integraciones">Integraciones con tu sistema de ventas</Link></li>
            {verDatos && <li><Link href="/configuracion/datos">Descargar los datos o eliminar la empresa</Link></li>}
          </ul>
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
      {editaEmpresa && (
        <section className="tarjeta mb" aria-labelledby="t-oc-sistema">
          <h2 id="t-oc-sistema">Órdenes de compra</h2>
          <ul className="lista-limpia">
            <li className="fila-dato"><Link href="/configuracion/formato-oc">Formato de órdenes para tu sistema</Link><span className="sec">Cómo salen las columnas, fechas y decimales cuando descargas tus OC.</span></li>
          </ul>
        </section>
      )}
      {arranque?.ok && (
        <section className="tarjeta mb" id="afinar" aria-labelledby="t-afinar">
          <h2 id="t-afinar">Afinar las sugerencias</h2>
          <p className="sec">Mientras más sepa de tu negocio, mejor te sugiero qué comprar. Responde lo que quieras, cuando quieras: lo que no respondas queda con el valor que dice cada pregunta.</p>
          <AfinarSugerencias respuestas={arranque.datos.respuestas} puedeEditar={editaEmpresa} />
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
                <li className="fila-dato" key={x.id}>
                  <span>
                    {x.nombre} <span className="cod">{x.codigo}</span>
                    <div className="sec">
                      {[ROL_SUCURSAL[x.rol] ?? x.rol, nombreRegion(x.region_codigo), x.vende_al_publico ? "vende al público" : "no vende al público"].join(", ")}
                    </div>
                    {gestionaSucursales && (
                      <details className="ayuda">
                        <summary>Editar</summary>
                        <form className="filtros" action={editarSucursal.bind(null, x.id, x.revision)}>
                          <div className="campo"><label htmlFor={`suc-nombre-${x.id}`}>Nombre</label><input id={`suc-nombre-${x.id}`} name="nombre" type="text" required minLength={2} maxLength={80} defaultValue={x.nombre} /></div>
                          <div className="campo">
                            <label htmlFor={`suc-region-${x.id}`}>Región</label>
                            <select id={`suc-region-${x.id}`} name="region_codigo" defaultValue={x.region_codigo ?? ""}>
                              <option value="">Sin región</option>
                              {Object.entries(REGIONES).map(([codigo, nombre]) => <option key={codigo} value={codigo}>{nombre}</option>)}
                            </select>
                          </div>
                          <label className="check"><input type="checkbox" name="vende_al_publico" value="si" defaultChecked={x.vende_al_publico} /> Vende al público</label>
                          <button className="btn sec2 peq" type="submit">Guardar</button>
                        </form>
                        {x.activa ? (
                          <form className="filtros" action={cambiarEstadoSucursal.bind(null, x.id, x.revision, false)}>
                            <label className="check">
                              <input type="checkbox" name="confirmo" value="si" required /> Confirmo que esta sucursal deja de recibir cargas y de calcularse. Sus datos quedan guardados.
                              {x.rol === "bodega_central" && <> {AVISO_BODEGA}</>}
                            </label>
                            <button className="btn sec2 peq" type="submit">Desactivar sucursal</button>
                          </form>
                        ) : (
                          <form className="filtros" action={cambiarEstadoSucursal.bind(null, x.id, x.revision, true)}>
                            <button className="btn sec2 peq" type="submit">Activar sucursal</button>
                          </form>
                        )}
                      </details>
                    )}
                  </span>
                  <span className={x.activa ? "chip verde" : "chip gris"}>{x.activa ? "Activa" : "Inactiva"}</span>
                </li>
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
      {editaEmpresa && <EncargadoCompras />}
      <section className="tarjeta" aria-labelledby="t-eq">
        <h2 id="t-eq">Equipo</h2>
        <ul className="lista-limpia">
          {m.ok && m.datos.datos.map((x) => (
            <li className="fila-dato" key={x.id}>
              <span>
                {x.usuario.nombre ?? x.usuario.correo}
                <div className="sec">{x.usuario.correo}</div>
                {gestionaUsuarios && x.estado === "activa" && x.usuario.correo.toLowerCase() !== miCorreo && (
                  <form className="acciones-fila" action={quitarPersona.bind(null, x.id, x.revision, x.usuario.nombre ?? x.usuario.correo)}>
                    <label className="check"><input type="checkbox" name="confirmo" value="si" required /> Confirmo que {x.usuario.nombre ?? x.usuario.correo} deja de entrar a esta empresa.</label>
                    <button className="btn sec2 peq" type="submit">Quitar de la empresa</button>
                  </form>
                )}
                {gestionaUsuarios && x.estado === "desactivada" && (
                  <form className="acciones-fila" action={devolverAcceso.bind(null, x.id, x.revision, x.usuario.nombre ?? x.usuario.correo)}>
                    <span className="chip gris">Sin acceso</span>
                    {/* Devolver el acceso a un Administrador pide confirmar que eres tú (RF-PLAT-034.CA4). */}
                    {esRolAdministrador(x.rol) && <CamposIdentidad id={`devolver-${x.id}`} segundaClave={segundaClave} />}
                    <button className="btn sec2 peq" type="submit">Devolver el acceso</button>
                  </form>
                )}
              </span>
              {esRolAdministrador(x.rol) || !s.ok || x.estado !== "activa" ? (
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
                <div className="sec">
                  {ROLES[x.rol] ?? x.rol}
                  {x.sucursal_ids.length > 0 && <> en {x.sucursal_ids.map((id) => nombreSucursal.get(id) ?? "Sucursal eliminada").join(", ")}</>}.
                  {x.invitada_por?.nombre && <> Invitó {x.invitada_por.nombre}.</>} Vence el {fecha(diaEnSantiago(x.vence_en))}. {CORREO[x.correo_estado] ?? x.correo_estado}.
                </div>
                {gestionaUsuarios && (
                  <div className="acciones-fila">
                    <form className="acciones-fila" action={reenviarInvitacion.bind(null, x.id, x.revision, x.correo)}>
                      {/* Reenviar la de un Administrador pide confirmar que eres tú (revisión 12-12-2026 #5). */}
                      {esRolAdministrador(x.rol) && <CamposIdentidad id={`reenviar-${x.id}`} segundaClave={segundaClave} />}
                      <button className="btn sec2 peq" type="submit">Reenviar</button>
                    </form>
                    <form action={cancelarInvitacion.bind(null, x.id, x.revision, x.correo)}>
                      <label className="check"><input type="checkbox" name="confirmo" value="si" required /> Confirmo que el enlace deja de servir.</label>
                      <button className="btn sec2 peq" type="submit">Cancelar invitación</button>
                    </form>
                  </div>
                )}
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
          <fieldset className="campo">
            <legend>Solo si invitas a un Administrador</legend>
            <CamposIdentidad id="invitar" segundaClave={segundaClave} />
          </fieldset>
          <button className="btn sec2" type="submit">Invitar</button>
        </form>
      </section>
    </>
  );
}
