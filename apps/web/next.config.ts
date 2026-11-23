import type { NextConfig } from "next";

import { cabecerasEstaticas } from "./src/lib/seguridad";

const configuracion: NextConfig = {
  reactStrictMode: true,
  // La web no anuncia con qué está hecha.
  poweredByHeader: false,
  // El proxy no corre sobre los archivos estáticos (`_next/static`, `_next/image`, `favicon.ico`); las cabeceras de
  // seguridad que no dependen de la petición (06 RF-SEG-018.CA1) se aplican aquí a todas las rutas.
  async headers() {
    return [
      {
        source: "/:path*",
        headers: Object.entries(cabecerasEstaticas()).map(([key, value]) => ({ key, value })),
      },
      {
        // El service worker siempre se pide de nuevo (proto/pwa): una versión vieja en caché no se actualizaría nunca.
        source: "/sw.js",
        headers: [
          { key: "Cache-Control", value: "no-cache, no-store, must-revalidate" },
          { key: "Service-Worker-Allowed", value: "/" },
        ],
      },
    ];
  },
};

export default configuracion;
