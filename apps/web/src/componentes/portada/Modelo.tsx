"use client";

import { type ReactNode, useEffect, useRef } from "react";

/** La pregunta sobre el modelo de reposición. Se abre sola cuando se llega por un enlace a `#modelo`. */
export function Modelo({ pregunta, children }: { pregunta: string; children: ReactNode }) {
  const detalle = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    const abrir = () => {
      const d = detalle.current;
      if (!d) return;
      d.open = true;
      d.querySelector("summary")?.focus({ preventScroll: true });
      d.scrollIntoView({ block: "start" });
    };
    const revisar = () => {
      if (location.hash === "#modelo") abrir();
    };
    // Si la dirección ya decía #modelo, volver a apretar el enlace no dispara `hashchange`.
    const enlace = (e: MouseEvent) => {
      if (location.hash === "#modelo" && e.target instanceof Element && e.target.closest('a[href="#modelo"]')) abrir();
    };
    revisar();
    window.addEventListener("hashchange", revisar);
    document.addEventListener("click", enlace);
    return () => {
      window.removeEventListener("hashchange", revisar);
      document.removeEventListener("click", enlace);
    };
  }, []);

  return (
    <details id="modelo" ref={detalle}>
      <summary>
        {pregunta}
        <span className="pt-mas" aria-hidden="true" />
      </summary>
      {children}
    </details>
  );
}
