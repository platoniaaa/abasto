"use client";

import { useEffect, useState } from "react";

/**
 * Lo primero que se ve al abrir la app: azul Abasto a pantalla completa con el logo al centro. Es el respaldo del Suspense
 * del layout del marco de la app (app/(app)/layout.tsx), así que dura lo que tarda la primera pantalla en llegar del servidor,
 * sin espera agregada: si la pantalla ya está lista cuando sale la respuesta, no se ve. En la app instalada sigue a la pantalla
 * del sistema, que usa el mismo azul (`background_color` del manifiesto).
 *
 * La región `status` va vacía en el HTML del servidor y el texto se escribe al montarse: los lectores de pantalla anuncian los
 * cambios de una región en vivo que ya existía, no el texto que llega junto con ella.
 */
export function CargaInicial() {
  const [aviso, setAviso] = useState("");
  useEffect(() => {
    const espera = setTimeout(() => setAviso("Abriendo Abasto…"), 50);
    return () => clearTimeout(espera);
  }, []);
  return (
    <div className="carga-inicial">
      {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
      <img src="/marca/abasto-logo-vertical-crema.png" alt="" width={560} height={418} fetchPriority="high" />
      <span className="oculto-visual" role="status">
        {aviso}
      </span>
    </div>
  );
}
