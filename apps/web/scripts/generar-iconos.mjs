// Genera los íconos de la app instalable (manifiesto y apple-touch-icon) desde el logo «a» carrito de public/marca.
// Uso, desde apps/web: node scripts/generar-iconos.mjs. Los PNG resultantes se versionan en public/iconos.
// - icono-*.png: el ícono redondeado tal cual (propósito «any»).
// - maskable-*.png: fondo petróleo de borde a borde y el símbolo dentro de la zona segura (círculo del 80 %), para Android.
// - apple-touch-icon.png (180): sin transparencia, iOS redondea las esquinas.
// Capacitor (paso futuro a tiendas) toma estos mismos archivos como fuente de sus íconos nativos.
import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import sharp from "sharp";

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..", "public");
const fuente = join(raiz, "marca", "abasto-logo-icono.png");
const destino = join(raiz, "iconos");
// El petróleo que trae pintado el PNG del logo (#095572, medido); con el de marca (#0E5A74) se notaría el borde del cuadro.
const PETROLEO = "#095572";
mkdirSync(destino, { recursive: true });

async function lleno(tamano, escala, archivo) {
  const interior = Math.round(tamano * escala);
  // Solo el interior del cuadro (sin su borde claro ni las esquinas redondeadas), que trae el símbolo completo.
  const logo = await sharp(fuente).extract({ left: 50, top: 50, width: 412, height: 412 }).flatten({ background: PETROLEO }).resize(interior, interior).toBuffer();
  await sharp({ create: { width: tamano, height: tamano, channels: 3, background: PETROLEO } })
    .composite([{ input: logo, gravity: "center" }])
    .removeAlpha()
    .png({ compressionLevel: 9 })
    .toFile(join(destino, archivo));
}

for (const t of [192, 512]) {
  await sharp(fuente).resize(t, t).png({ compressionLevel: 9 }).toFile(join(destino, `icono-${t}.png`));
  await lleno(t, 0.75, `maskable-${t}.png`);
}
await lleno(180, 0.85, "apple-touch-icon.png");
console.log("Íconos listos en", destino);
