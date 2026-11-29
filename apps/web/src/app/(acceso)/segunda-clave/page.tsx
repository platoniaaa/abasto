import "../../../componentes/acceso/acceso.css";

import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { tieneContrasena } from "../../../lib/auth/cuenta_propia";
import { nombresProveedores, proveedoresActivos } from "../../../lib/auth/proveedores";
import { segundaClaveObligatoria } from "../../../lib/auth/segunda_clave";
import { obtenerAuth } from "../../../lib/auth/servidor";
import { sesionActual } from "../../../lib/auth/sesion";
import { Activar } from "./Activar";

export const metadata: Metadata = { title: "Segunda clave" };

/** Cuando la segunda clave es obligatoria (ABASTO_2FA_OBLIGATORIA=si), por qué se pide. */
const MOTIVOS: Record<string, string> = {
  duenos: "Los Administradores de una empresa necesitan una segunda clave para seguir.",
  plataforma: "El panel de Abasto necesita una segunda clave para entrar.",
};

/**
 * Activar la segunda clave (2FA, B10). Desde el 28-11-2026 es voluntaria (ABASTO_2FA_OBLIGATORIA=no en producción): se llega desde
 * /perfil y al terminar se vuelve ahí. Si se vuelve a exigir, las puertas mandan aquí con `?motivo=` y se sigue a lo que se iba a abrir.
 * Better Auth pide la contraseña para activarla: quien entró con Google y no tiene una, primero la crea.
 */
export default async function SegundaClave({ searchParams }: { searchParams: Promise<{ motivo?: string }> }) {
  const sesion = await sesionActual();
  if (!sesion) redirect("/entrar");
  if (sesion.segundaClave) redirect(sesion.esSuperAdmin ? "/plataforma" : "/perfil");
  const { motivo: motivoUrl } = await searchParams;
  const motivo = segundaClaveObligatoria() && motivoUrl && Object.hasOwn(MOTIVOS, motivoUrl) ? motivoUrl : "";
  const conContrasena = await tieneContrasena(sesion.authUserId);
  const proveedor = conContrasena ? "" : nombresProveedores(proveedoresActivos(obtenerAuth().config));
  return (
    <div className="cuenta segunda-clave">
      <div className="cuenta__cabeza">
        <h1>Activa tu segunda clave</h1>
        <p className="sec sin-margen">
          {motivo
            ? `${MOTIVOS[motivo]} Cada vez que entres te pediremos el código de 6 dígitos de tu app.`
            : "Es opcional. Además de tu contraseña, al entrar te pediremos un código de 6 dígitos que muestra tu celular. Así nadie entra solo con tu contraseña."}
        </p>
      </div>
      {conContrasena ? (
        <Activar motivo={motivo} />
      ) : (
        <div className="cuenta segunda-clave__sin-contrasena" role="status">
          <p className="sin-margen">
            {proveedor ? `Entras con ${proveedor} y tu cuenta todavía no tiene contraseña.` : "Tu cuenta todavía no tiene contraseña."} La segunda clave va junto a una contraseña: primero crea una y
            después vuelve aquí.
          </p>
          <Link className="btn" href="/recuperar?crear=1">
            Crear mi contraseña
          </Link>
        </div>
      )}
      {!motivo && (
        <p className="sin-margen">
          <Link href="/perfil">Ahora no, volver a mi perfil</Link>
        </p>
      )}
    </div>
  );
}
