// Manifiesto de la app instalable (proto/pwa). Next.js lo sirve en /manifest.webmanifest y pone el <link> en todas las páginas.
// Es también la fuente del paso futuro a App Store y Play Store: Capacitor envuelve esta misma web (ver
// docs/operacion/app-instalable.md), así que nombre, colores, íconos y accesos directos se cambian aquí y en un solo lugar.
import type { MetadataRoute } from "next";

export const PETROLEO = "#0E5A74";
export const CREMA = "#F6F1E7";

export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/inicio",
    name: "Abasto",
    short_name: "Abasto",
    description: "Abasto, tu comprador digital: calcula tus compras y arma las órdenes para tu «dale».",
    lang: "es-CL",
    dir: "ltr",
    start_url: "/inicio?origen=app",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: PETROLEO,
    theme_color: PETROLEO,
    categories: ["business", "productivity"],
    icons: [
      { src: "/iconos/icono-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/iconos/icono-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/iconos/maskable-192.png", sizes: "192x192", type: "image/png", purpose: "maskable" },
      { src: "/iconos/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    shortcuts: [
      { name: "Inicio", short_name: "Inicio", url: "/inicio?origen=acceso", icons: [{ src: "/iconos/icono-192.png", sizes: "192x192" }] },
      {
        name: "Órdenes por aprobar",
        short_name: "Por aprobar",
        url: "/ordenes?origen=acceso#t-aprobar",
        icons: [{ src: "/iconos/icono-192.png", sizes: "192x192" }],
      },
    ],
  };
}
