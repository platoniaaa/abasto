"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";

import { textoContador } from "../../lib/avisos";
import { type Accion, type Actor, puede } from "../../lib/permisos";
import { limpiarDispositivo, soltarSuscripcionAjena } from "../../componentes/app/dispositivo";
import { InvitacionInstalar } from "../../componentes/app/InvitacionInstalar";
import { salir } from "./acciones";
import { consultarSuscripcion, quitarSuscripcion } from "./perfil/acciones_push";
import { PanelAbastin, type Uso, abrirAbastin } from "./PanelAbastin";

// Cada entrada del menú pide una acción de la matriz: el Comprador no ve Configuración y el Encargado tampoco ve Cargas.
const ENLACES: { ruta: string; texto: string; trazo: string; accion: Accion }[] = [
  { ruta: "/inicio", texto: "Inicio", trazo: "M3 11l9-7 9 7v9a1 1 0 01-1 1h-5v-6H9v6H4a1 1 0 01-1-1z", accion: "productos.ver" },
  { ruta: "/abastin", texto: "Abastín te trae", trazo: "M4 5h16v11H9l-5 4zM8 10l2 2 4-4", accion: "productos.ver" },
  { ruta: "/sugerencias", texto: "Sugerencias", trazo: "M4 6h16M4 12h10M4 18h6M17 15l2 2 3-4", accion: "productos.ver" },
  { ruta: "/prueba-con-el-pasado", texto: "Prueba con el pasado", trazo: "M3 12a9 9 0 109-9 9 9 0 00-7 3.3M3 4v4h4M12 7v5l3 2", accion: "productos.ver" },
  { ruta: "/datos", texto: "Cargas", trazo: "M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3", accion: "productos.editar" },
  { ruta: "/ordenes", texto: "Órdenes de compra", trazo: "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6", accion: "productos.ver" },
  { ruta: "/productos", texto: "Productos", trazo: "M4 7l8-4 8 4-8 4zM4 7v10l8 4 8-4V7M12 11v10", accion: "productos.ver" },
  { ruta: "/proveedores", texto: "Proveedores", trazo: "M3 7h11v9H3zM14 10h4l3 3v3h-7M7 19a2 2 0 100-4 2 2 0 000 4zM17 19a2 2 0 100-4 2 2 0 000 4z", accion: "proveedores.ver" },
  { ruta: "/indicadores", texto: "Indicadores", trazo: "M4 20V10M10 20V4M16 20v-7M22 20H2", accion: "productos.ver" },
  { ruta: "/configuracion", texto: "Configuración", trazo: "M12 15a3 3 0 100-6 3 3 0 000 6zM4 12h2M18 12h2M12 4v2M12 18v2", accion: "usuarios.ver" },
];
const TRAZO_ABASTIN = "M4 5h16v11H9l-5 4z";

// El grupo «Ver»: pantallas de solo lectura, para mirar lo cargado. Órdenes de compra sigue aparte: es donde se trabaja.
const ENLACES_VER: typeof ENLACES = [
  { ruta: "/stock", texto: "Stock", trazo: "M3 8l9-5 9 5v8l-9 5-9-5zM3 8l9 5 9-5M12 13v8", accion: "productos.ver" },
  { ruta: "/ventas", texto: "Ventas", trazo: "M3 17l6-6 4 4 8-8M15 7h6v6", accion: "productos.ver" },
  { ruta: "/compras", texto: "Compras", trazo: "M3 4h2l3 11h10l3-8H6M10 20a1 1 0 100-2 1 1 0 000 2zM17 20a1 1 0 100-2 1 1 0 000 2z", accion: "productos.ver" },
];

function Icono({ trazo }: { trazo: string }) {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <path d={trazo} />
    </svg>
  );
}

export type Enlace = { ruta: string; texto: string; trazo: string };
/** Las entradas del menú que dependen del plan o del rol (B2 y B8): Traslados con la red, Plan y soporte para el Administrador. */
export const TRAZO_TRASLADOS = "M4 7h13l-3-3M20 17H7l3 3";
export const TRAZO_PLAN = "M4 5h16v14H4zM8 9h8M8 13h5";

export function MarcoFlujo({
  empresa,
  detalle,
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
  detalle: string;
  /** Sin rol (modo soporte del equipo de Abasto) se ve el menú completo; la API igual aplica el alcance. */
  rol?: Actor | null;
  avisoAbastin: string | null;
  usoAbastin?: Uso | null;
  /** El plan deja que Abastín envíe el pedido al proveedor (Premium); en Gratis el botón de la tarjeta solo aprueba. */
  enviaPedidos?: boolean;
  extras?: Enlace[];
  /** Avisos sin leer de la persona en esta empresa (se cuenta al cargar la página). */
  noLeidos?: number;
  soporte?: ReactNode;
  aviso?: ReactNode;
  children: ReactNode;
}) {
  const actual = usePathname();
  const base = ENLACES.filter((e) => rol === null || puede(e.accion, rol));
  const enlaces = [...base.filter((e) => e.ruta !== "/indicadores" && e.ruta !== "/configuracion"), ...extras.filter((e) => e.ruta === "/traslados"), ...base.filter((e) => e.ruta === "/indicadores"), ...extras.filter((e) => e.ruta !== "/traslados"), ...base.filter((e) => e.ruta === "/configuracion")];
  const ver = ENLACES_VER.filter((e) => rol === null || puede(e.accion, rol));
  // El grupo va después de Cargas y antes de Órdenes de compra (el Encargado, sin Cargas, lo ve en el mismo lugar).
  const corte = enlaces.findIndex((e) => e.ruta === "/ordenes");
  const hasta = corte === -1 ? enlaces.length : corte;
  const [abierto, setAbierto] = useState(false);
  const entrada = (e: Enlace) => (
    <li key={e.ruta}>
      <Link href={e.ruta} aria-current={actual.startsWith(e.ruta) ? "page" : undefined} onClick={() => setAbierto(false)}>
        <Icono trazo={e.trazo} />
        {e.texto}
      </Link>
    </li>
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
          {enlaces.slice(0, hasta).map(entrada)}
          {ver.length > 0 && (
            <li className="grupo">
              <span className="grupo-titulo" id="menu-ver">
                Ver
              </span>
              <ul aria-labelledby="menu-ver">{ver.map(entrada)}</ul>
            </li>
          )}
          {enlaces.slice(hasta).map(entrada)}
          <li className="solo-movil">
            <Link href="/avisos" aria-current={actual.startsWith("/avisos") ? "page" : undefined} onClick={() => setAbierto(false)}>
              <Icono trazo="M6 9a6 6 0 0112 0v5l2 3H4l2-3zM10 20h4" />
              {textoContador(noLeidos)}
            </Link>
          </li>
          <li className="solo-movil">
            <Link href="/perfil" aria-current={actual.startsWith("/perfil") ? "page" : undefined} onClick={() => setAbierto(false)}>
              <Icono trazo="M12 12a4 4 0 100-8 4 4 0 000 8zM4 21a8 8 0 0116 0" />
              Mi perfil
            </Link>
          </li>
          <li>
            <button type="button" onClick={() => abrirAbastin()}>
              <Icono trazo={TRAZO_ABASTIN} />
              Abastín
            </button>
          </li>
        </ul>
      </nav>
      {abierto && <button className="velo" type="button" aria-label="Cerrar menú" onClick={() => setAbierto(false)} />}
      <div className="principal">
        <header className="barra">
          <button className="btn sec2 peq btn-menu" type="button" aria-controls="lateral" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
            Menú
          </button>
          <div>
            <div className="empresa">{empresa}</div>
            <div className="rol">{detalle}</div>
          </div>
          <div className="der">
            <button className="btn sec2 peq" type="button" aria-label="Abrir Abastín" onClick={() => abrirAbastin()}>
              <Icono trazo={TRAZO_ABASTIN} />
              <span className="txt-btn">Abastín</span>
            </button>
            <Link className="btn fantasma peq solo-ancho" href="/avisos">
              {textoContador(noLeidos)}
            </Link>
            <Link className="btn fantasma peq solo-ancho" href="/perfil">
              Mi perfil
            </Link>
            <form
              action={async () => {
                // Antes de cerrar la sesión: sin cachés, sin push en este navegador (proto/pwa).
                await limpiarDispositivo(quitarSuscripcion);
                await salir();
              }}
            >
              <button className="btn fantasma peq" type="submit" aria-label="Cerrar sesión">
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
          <span>Abasto · Montos en CLP sin IVA · Hora de Santiago</span>
          <Link href="/terminos">Términos de servicio</Link>
          <Link href="/privacidad">Política de privacidad</Link>
        </footer>
      </div>
      <PanelAbastin avisoInicial={avisoAbastin} usoInicial={usoAbastin} enviaPedidos={enviaPedidos} />
    </div>
  );
}
