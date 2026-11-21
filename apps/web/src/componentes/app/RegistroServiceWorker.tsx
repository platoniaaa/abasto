"use client";

// Registra /sw.js en todas las páginas (proto/pwa). Sin service worker la web funciona igual: solo no se puede instalar.
import { useEffect } from "react";

export function RegistroServiceWorker() {
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js", { scope: "/", updateViaCache: "none" }).catch(() => undefined);
  }, []);
  return null;
}
