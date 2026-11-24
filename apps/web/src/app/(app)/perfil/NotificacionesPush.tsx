"use client";

// Activar o desactivar las notificaciones push en este navegador (proto/pwa). Llegan solo los avisos importantes (orden lista para
// aprobar y alertas) que la persona no apagó en sus preferencias, y solo de la empresa activa.
import { useEffect, useState } from "react";

import { borrarLocal, leerLocal } from "../../../componentes/app/dispositivo";
import { CLAVE_ENDPOINT_LOCAL, claveDeServidor, navegadorLegible, suscripcionLocal, suscripcionParaApi } from "../../../lib/pwa";
import { consultarSuscripcion, guardarSuscripcion, quitarSuscripcion } from "./acciones_push";

type Props = { disponible: boolean; simulada: boolean; clavePublica: string | null };
type Estado = "cargando" | "no_soportado" | "bloqueado" | "activas" | "inactivas";

async function endpointActual(simulada: boolean): Promise<string | null> {
  if (simulada) return leerLocal(CLAVE_ENDPOINT_LOCAL);
  const registro = await navigator.serviceWorker.ready;
  return (await registro.pushManager.getSubscription())?.endpoint ?? null;
}

export function NotificacionesPush({ disponible, simulada, clavePublica }: Props) {
  const [estado, setEstado] = useState<Estado>("cargando");
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  useEffect(() => {
    void (async () => {
      const soporta = "serviceWorker" in navigator && "Notification" in window && (simulada || "PushManager" in window);
      if (!soporta || !disponible) return setEstado("no_soportado");
      if (Notification.permission === "denied") return setEstado("bloqueado");
      const endpoint = await endpointActual(simulada).catch(() => null);
      if (!endpoint) return setEstado("inactivas");
      const r = await consultarSuscripcion(endpoint);
      setEstado(r.ok && r.estado.esta ? "activas" : "inactivas");
    })();
  }, [disponible, simulada]);

  async function activar() {
    setOcupado(true);
    setMensaje(null);
    try {
      const permiso = await Notification.requestPermission();
      if (permiso !== "granted") {
        setEstado(permiso === "denied" ? "bloqueado" : "inactivas");
        return;
      }
      let suscripcion;
      if (simulada) {
        suscripcion = suscripcionLocal();
      } else {
        if (!clavePublica) throw new Error("sin clave");
        const registro = await navigator.serviceWorker.ready;
        const real = await registro.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: claveDeServidor(clavePublica) });
        suscripcion = suscripcionParaApi(real.toJSON(), navegadorLegible(navigator.userAgent));
      }
      if (!suscripcion) throw new Error("suscripción incompleta");
      const r = await guardarSuscripcion(suscripcion);
      if (!r.ok) {
        setMensaje(r.mensaje);
        return;
      }
      if (simulada) window.localStorage.setItem(CLAVE_ENDPOINT_LOCAL, suscripcion.endpoint);
      setEstado("activas");
      setMensaje("Listo: te avisaremos aquí cuando haya una orden para aprobar o una alerta importante.");
    } catch {
      setMensaje("Este navegador no pudo activar las notificaciones. Prueba de nuevo o desde la app instalada.");
    } finally {
      setOcupado(false);
    }
  }

  async function desactivar() {
    setOcupado(true);
    setMensaje(null);
    try {
      const endpoint = await endpointActual(simulada);
      if (endpoint) await quitarSuscripcion(endpoint);
      if (simulada) borrarLocal(CLAVE_ENDPOINT_LOCAL);
      else await (await (await navigator.serviceWorker.ready).pushManager.getSubscription())?.unsubscribe();
      setEstado("inactivas");
      setMensaje("Desactivamos las notificaciones en este navegador.");
    } finally {
      setOcupado(false);
    }
  }

  return (
    <section className="tarjeta mt" aria-labelledby="t-push" data-prueba="notificaciones-push" data-estado={estado}>
      <h2 id="t-push">Notificaciones en este teléfono</h2>
      <p className="sec">
        Te avisamos cuando una orden está lista para aprobar y cuando hay una alerta importante. Al tocar el aviso se abre la orden. Respetamos los avisos que
        apagaste en <a href="/perfil/avisos">Preferencias de avisos</a>: esa casilla vale para el correo y para estas notificaciones.
      </p>
      {simulada && <p className="sec">Ambiente local: los avisos no salen a internet; los ves en «Push simulados» (/dev/push).</p>}
      {mensaje && (
        <p role="status" className="sec">
          {mensaje}
        </p>
      )}
      {estado === "no_soportado" && <p>Este navegador no admite notificaciones. En iPhone, primero instala Abasto en tu pantalla de inicio.</p>}
      {estado === "bloqueado" && <p>Bloqueaste las notificaciones de Abasto. Puedes permitirlas en los ajustes del navegador.</p>}
      {estado === "inactivas" && (
        <button className="btn" type="button" disabled={ocupado} onClick={() => void activar()}>
          Activar notificaciones
        </button>
      )}
      {estado === "activas" && (
        <button className="btn sec2" type="button" disabled={ocupado} onClick={() => void desactivar()}>
          Desactivar en este navegador
        </button>
      )}
    </section>
  );
}
