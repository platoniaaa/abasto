"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";

import { MAXIMO_CONTADOR, textoContador } from "../../lib/avisos";
import { type Accion, type Actor, puede } from "../../lib/permisos";
import { limpiarDispositivo, soltarSuscripcionAjena } from "../../componentes/app/dispositivo";
import { InvitacionInstalar } from "../../componentes/app/InvitacionInstalar";
import { IconoArmazon, type NombreIcono } from "../../componentes/armazon/IconoArmazon";
import { MarcoAcceso } from "../../componentes/armazon/MarcoAcceso";
import { salir } from "./acciones";
import { consultarSuscripcion, quitarSuscripcion } from "./perfil/acciones_push";
import { PanelAbastin, type Uso, abrirAbastin } from "./PanelAbastin";

type EnlaceMenu = { ruta: string; texto: string; icono: NombreIcono; accion: Accion };

// El menú en grupos, para que lo diario se encuentre primero. Cada entrada pide una acción de la matriz: el Comprador no ve
// Configuración y el Encargado tampoco ve Cargas. Abasto es uno solo (el botón de la cabecera); su bandeja se llama por lo que
// tiene: las órdenes que esperan tu aprobación.
const COMPRAR: EnlaceMenu[] = [
  { ruta: "/inicio", texto: "Inicio", icono: "inicio", accion: "productos.ver" },
  { ruta: "/sugerencias", texto: "Sugerencias", icono: "sugerencias", accion: "productos.ver" },
  { ruta: "/abastin", texto: "Órdenes por aprobar", icono: "bandeja", accion: "productos.ver" },
  { ruta: "/ordenes", texto: "Órdenes de compra", icono: "ordenes", accion: "productos.ver" },
  { ruta: "/pedidos", texto: "Pedidos", icono: "pedidos", accion: "productos.ver" },
];

// Lo que se carga y se completa: las planillas y las fichas.
const DATOS: EnlaceMenu[] = [
  { ruta: "/datos", texto: "Cargas", icono: "cargas", accion: "productos.editar" },
  { ruta: "/productos", texto: "Productos", icono: "productos", accion: "productos.ver" },
  { ruta: "/proveedores", texto: "Proveedores", icono: "proveedores", accion: "proveedores.ver" },
];

// El grupo «Ver»: pantallas de solo lectura, para mirar lo cargado y cómo va.
const ENLACES_VER: EnlaceMenu[] = [
  { ruta: "/stock", texto: "Stock", icono: "stock", accion: "productos.ver" },
  { ruta: "/ventas", texto: "Ventas", icono: "ventas", accion: "productos.ver" },
  { ruta: "/compras", texto: "Compras", icono: "compras", accion: "productos.ver" },
  { ruta: "/indicadores", texto: "Indicadores", icono: "indicadores", accion: "productos.ver" },
  { ruta: "/prueba-con-el-pasado", texto: "Prueba con el pasado", icono: "pasado", accion: "productos.ver" },
];

const CONFIGURACION: EnlaceMenu = { ruta: "/configuracion", texto: "Configuración", icono: "configuracion", accion: "usuarios.ver" };

/** Las entradas del menú que dependen del plan o del rol (B2 y B8): Traslados con la red, Plan y soporte para el Administrador. */
export type Enlace = { ruta: string; texto: string; icono: NombreIcono };

export function MarcoFlujo({
  empresa,
  persona,
  cargo,
  insignia,
  rol = null,
  avisoAbastin,
  usoAbastin = null,
  enviaPedidos = true,
  extras = [],
  noLeidos = 0,
  soporte = null,
  aviso = null,
  children,
}: {
  empresa: string;
  /** Quién usa la app y con qué rol, en palabras («Ana Pérez», «Comprador»). */
  persona: string;
  cargo: string;
  /** La insignia junto al nombre de la empresa: el plan («Gratis», «Plan Premium») o, en modo soporte, el alcance. */
  insignia: string;
  /** Sin rol (modo soporte del equipo de Abasto) se ve el menú completo; la API igual aplica el alcance. */
  rol?: Actor | null;
  avisoAbastin: string | null;
  usoAbastin?: Uso | null;
  /** El plan deja que Abasto envíe el pedido al proveedor (Premium); en Gratis el botón de la tarjeta solo aprueba. */
  enviaPedidos?: boolean;
  extras?: Enlace[];
  /** Avisos sin leer de la persona en esta empresa (se cuenta al cargar la página). */
  noLeidos?: number;
  soporte?: ReactNode;
  aviso?: ReactNode;
  children: ReactNode;
}) {
  const actual = usePathname();
  const puedeVer = (e: EnlaceMenu) => rol === null || puede(e.accion, rol);
  // Traslados es de comprar (mueve stock entre sucursales); Plan y soporte va al pie, con Configuración.
  const comprar: Enlace[] = [...COMPRAR.filter(puedeVer), ...extras.filter((e) => e.ruta === "/traslados")];
  const datos = DATOS.filter(puedeVer);
  const ver = ENLACES_VER.filter(puedeVer);
  const pie: Enlace[] = [...(puedeVer(CONFIGURACION) ? [CONFIGURACION] : []), ...extras.filter((e) => e.ruta !== "/traslados")];
  const grupos: [string, string, Enlace[]][] = [
    ["menu-comprar", "Comprar", comprar],
    ["menu-datos", "Tus datos", datos],
    ["menu-ver", "Ver", ver],
  ];
  const [abierto, setAbierto] = useState(false);
  const entrada = (e: Enlace) => (
    <li key={e.ruta}>
      <Link href={e.ruta} aria-current={actual.startsWith(e.ruta) ? "page" : undefined} onClick={() => setAbierto(false)}>
        <IconoArmazon nombre={e.icono} />
        {e.texto}
      </Link>
    </li>
  );
  // El número de avisos sin leer va en una etiqueta ámbar; quien usa lector de pantalla oye el mismo texto de siempre.
  const sinLeer = noLeidos > 0 && (
    <span className="contador" aria-hidden="true">
      {noLeidos > MAXIMO_CONTADOR ? `${MAXIMO_CONTADOR}+` : noLeidos}
    </span>
  );
  // Un teléfono compartido o un cambio de empresa: el push de este navegador queda solo para quien está aquí (proto/pwa).
  // En modo soporte no se toca: no es la persona dueña de la suscripción.
  useEffect(() => {
    if (soporte) return;
    void soltarSuscripcionAjena(async (endpoint) => {
      const r = await consultarSuscripcion(endpoint);
      return r.ok ? { ok: true, esta: r.estado.esta ?? undefined } : { ok: false };
    });
  }, [empresa, soporte]);
  // El último paso del alta (la bienvenida) va en el mismo marco que «Cuenta» y «Tu negocio», sin el menú de la app: la secuencia
  // no cambia de marco a la mitad. Al llegar a Inicio aparece el menú completo.
  if (actual.startsWith("/arranque")) {
    return (
      <>
        {soporte}
        {aviso}
        <MarcoAcceso>{children}</MarcoAcceso>
      </>
    );
  }
  return (
    <div className="app">
      <a className="saltar" href="#contenido">
        Saltar al contenido
      </a>
      <nav className={abierto ? "lateral abierta" : "lateral"} id="lateral" aria-label="Menú principal">
        <Link className="marca" href="/inicio" aria-label="abasto, ir al inicio" onClick={() => setAbierto(false)}>
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
          <img src="/marca/abasto-logo-horizontal-crema.png" alt="" width={720} height={152} />
        </Link>
        <ul className="menu">
          {grupos.map(([id, titulo, lista]) =>
            lista.length > 0 ? (
              <li className="grupo" key={id}>
                <span className="grupo-titulo" id={id}>
                  {titulo}
                </span>
                <ul aria-labelledby={id}>{lista.map(entrada)}</ul>
              </li>
            ) : null,
          )}
          {pie.length > 0 && (
            <li className="grupo grupo--pie">
              <ul aria-label="Tu cuenta y tu empresa">{pie.map(entrada)}</ul>
            </li>
          )}
          <li className="solo-movil">
            <Link href="/avisos" aria-label={textoContador(noLeidos)} aria-current={actual.startsWith("/avisos") ? "page" : undefined} onClick={() => setAbierto(false)}>
              <IconoArmazon nombre="avisos" />
              Avisos
              {sinLeer}
            </Link>
          </li>
          <li className="solo-movil">
            <Link href="/perfil" aria-current={actual.startsWith("/perfil") ? "page" : undefined} onClick={() => setAbierto(false)}>
              <IconoArmazon nombre="perfil" />
              Mi perfil
            </Link>
          </li>
        </ul>
        {/* En el celular la cabecera solo tiene espacio para el nombre de la empresa: quién eres y tu plan van aquí. */}
        <p className="pie-lat">
          <span className="persona">{persona}</span>
          <span>{cargo}</span>
          <span className="chip gris">{insignia}</span>
        </p>
      </nav>
      {abierto && <button className="velo" type="button" aria-label="Cerrar menú" onClick={() => setAbierto(false)} />}
      <div className="principal">
        <header className="barra">
          <button className="btn sec2 peq btn-menu" type="button" aria-controls="lateral" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
            <IconoArmazon nombre="menu" />
            Menú
          </button>
          <div className="identidad">
            <div className="identidad-empresa">
              <span className="empresa">{empresa}</span>
              <span className="chip gris">{insignia}</span>
            </div>
            <div className="rol">
              <span className="persona">{persona}</span>
              <span>{cargo}</span>
            </div>
          </div>
          <div className="der">
            <button className="btn sec2 peq" type="button" aria-label="Abrir Abasto" onClick={() => abrirAbastin()}>
              <IconoArmazon nombre="abastin" />
              <span className="txt-btn">Abasto</span>
            </button>
            <Link className="btn fantasma peq solo-ancho" href="/avisos" aria-label={textoContador(noLeidos)}>
              <IconoArmazon nombre="avisos" />
              Avisos
              {sinLeer}
            </Link>
            <Link className="btn fantasma peq solo-ancho" href="/perfil">
              <IconoArmazon nombre="perfil" />
              Mi perfil
            </Link>
            <form
              action={async () => {
                // Antes de cerrar la sesión: sin cachés, sin push en este navegador (proto/pwa).
                await limpiarDispositivo(quitarSuscripcion);
                await salir();
              }}
            >
              <button className="btn fantasma peq btn-salir" type="submit" aria-label="Cerrar sesión">
                <IconoArmazon nombre="salir" />
                <span className="txt-largo">Cerrar sesión</span>
                <span className="txt-corto">Salir</span>
              </button>
            </form>
          </div>
        </header>
        {soporte}
        {aviso}
        <InvitacionInstalar />
        <main id="contenido" tabIndex={-1}>
          {children}
        </main>
        <footer className="pie">
          <span>Montos en CLP sin IVA. Hora de Santiago.</span>
          <span className="pie-enlaces">
            <Link href="/terminos">Términos de servicio</Link>
            <Link href="/privacidad">Política de privacidad</Link>
          </span>
        </footer>
      </div>
      <PanelAbastin avisoInicial={avisoAbastin} usoInicial={usoAbastin} enviaPedidos={enviaPedidos} />
    </div>
  );
}
