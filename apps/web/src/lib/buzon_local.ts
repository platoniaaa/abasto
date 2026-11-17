import "server-only";

// Solo ambiente local: el correo es el buzón de archivos de `ABASTO_BUZON_DIR` (D16). Para probar sin correo real, la pantalla del
// equipo muestra el enlace de la última invitación que el trabajador dejó en el buzón para ese correo. Fuera de `local` no lee nada.
// TODO(definitiva): sale cuando exista el correo real.
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

type RegistroBuzon = { creado_en?: string; tipo?: string; destinatario?: string; enlaces?: string[] };

export async function enlaceDeInvitacionLocal(correo: string): Promise<string | null> {
  const carpeta = process.env.ABASTO_BUZON_DIR;
  if (process.env.ABASTO_AMBIENTE !== "local" || !carpeta) return null;
  let nombres: string[];
  try {
    nombres = (await readdir(carpeta)).filter((n) => n.endsWith(".json")).sort().reverse();
  } catch {
    return null;
  }
  const buscado = correo.trim().toLowerCase();
  for (const nombre of nombres.slice(0, 200)) {
    try {
      const registro = JSON.parse(await readFile(path.join(carpeta, nombre), "utf-8")) as RegistroBuzon;
      if (registro.tipo === "invitacion" && registro.destinatario?.toLowerCase() === buscado) return registro.enlaces?.[0] ?? null;
    } catch {
      // Un archivo a medio escribir se salta: el `.json` se escribe después del `.eml`.
    }
  }
  return null;
}
