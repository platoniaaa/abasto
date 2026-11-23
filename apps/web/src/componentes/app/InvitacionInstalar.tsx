"use client";

// Invitación discreta a instalar Abasto (proto/pwa). En Android y en Chrome/Edge de escritorio usa el aviso nativo
// (`beforeinstallprompt`) detrás de un botón; en iPhone, donde no existe, explica los pasos (Compartir → Agregar a inicio). Se
// puede cerrar y no vuelve en 30 días. No aparece si Abasto ya está abierto como app.
import { useEffect, useState } from "react";

import { CLAVE_INVITACION_CERRADA, debeInvitar, enModoApp, esIos } from "../../lib/pwa";
import { leerLocal } from "./dispositivo";

type AvisoInstalacion = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: "accepted" | "dismissed" }> };

export function InvitacionInstalar() {
  const [aviso, setAviso] = useState<AvisoInstalacion | null>(null);
  const [ios, setIos] = useState(false);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const standalone = enModoApp(window.matchMedia?.("(display-mode: standalone)").matches ?? false, (navigator as Navigator & { standalone?: boolean }).standalone);
    if (standalone || !debeInvitar(leerLocal(CLAVE_INVITACION_CERRADA))) return;
    const alAviso = (e: Event) => {
      e.preventDefault();
      setAviso(e as AvisoInstalacion);
      setVisible(true);
    };
    const alInstalar = () => setVisible(false);
    window.addEventListener("beforeinstallprompt", alAviso);
    window.addEventListener("appinstalled", alInstalar);
    // En iPhone no hay aviso nativo: la explicación aparece un momento después de cargar, para no tapar la pantalla de entrada.
    const espera = esIos(navigator.userAgent, navigator.maxTouchPoints)
      ? window.setTimeout(() => {
          setIos(true);
          setVisible(true);
        }, 1500)
      : undefined;
    return () => {
      window.clearTimeout(espera);
      window.removeEventListener("beforeinstallprompt", alAviso);
      window.removeEventListener("appinstalled", alInstalar);
    };
  }, []);

  function cerrar() {
    try {
      window.localStorage.setItem(CLAVE_INVITACION_CERRADA, String(Date.now()));
    } catch {
      // sin almacenamiento la invitación vuelve en la próxima visita: no es grave
    }
    setVisible(false);
  }

  async function instalar() {
    if (!aviso) return;
    await aviso.prompt();
    const { outcome } = await aviso.userChoice;
    setAviso(null);
    if (outcome === "dismissed") cerrar();
    else setVisible(false);
  }

  if (!visible) return null;
  return (
    <aside className="invitacion-instalar" aria-label="Instalar Abasto" data-prueba="invitacion-instalar">
      {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
      <img src="/iconos/icono-192.png" alt="" width={40} height={40} />
      <div className="texto">
        <strong>Instala Abasto en tu teléfono</strong>
        {ios ? (
          <span>
            Toca <b>Compartir</b> <span aria-hidden="true">(el cuadrado con la flecha)</span> y luego <b>Agregar a inicio</b>.
          </span>
        ) : (
          <span>Ábrelo desde tu pantalla de inicio, como una app.</span>
        )}
      </div>
      {!ios && aviso && (
        <button className="btn peq" type="button" onClick={() => void instalar()}>
          Instalar
        </button>
      )}
      <button className="btn fantasma peq" type="button" aria-label="Cerrar la invitación a instalar" onClick={cerrar}>
        Ahora no
      </button>
    </aside>
  );
}
