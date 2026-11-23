"use client";

// Registra /sw.js en todas las páginas (proto/pwa). Sin service worker la web funciona igual: solo no se puede instalar.
// También escucha el «ir» del service worker al tocar un aviso: en iPhone `navigate()` puede no existir, y la página navega sola.
import { useRouter } from "next/navigation";
import { useEffect } from "react";

export function RegistroServiceWorker() {
  const router = useRouter();
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js", { scope: "/", updateViaCache: "none" }).catch(() => undefined);
    const alMensaje = (evento: MessageEvent) => {
      const datos = evento.data as { tipo?: unknown; url?: unknown } | null;
      if (datos?.tipo !== "ir" || typeof datos.url !== "string") return;
      // Solo rutas de Abasto (el service worker ya las filtró con urlSegura; se revisa otra vez).
      const url = new URL(datos.url, window.location.origin);
      if (url.origin !== window.location.origin) return;
      const ruta = url.pathname + url.search;
      if (ruta !== window.location.pathname + window.location.search) router.push(ruta);
    };
    navigator.serviceWorker.addEventListener("message", alMensaje);
    return () => navigator.serviceWorker.removeEventListener("message", alMensaje);
  }, [router]);
  return null;
}
