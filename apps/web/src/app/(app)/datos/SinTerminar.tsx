import { diaEnSantiago, fecha, hora24 } from "../../../lib/formato";
import { descartarCarga } from "./acciones";
import { NOMBRE, type Tipo } from "./carga";

export type CargaSinTerminar = {
  id: string;
  tipo: Tipo;
  nombre_archivo: string;
  tamano_bytes: number;
  estado: "subiendo" | "lista" | "rechazada";
  actualizado_en: string;
};

const ESTADO: Record<CargaSinTerminar["estado"], string> = {
  subiendo: "subiendo o sin terminar de subir",
  lista: "revisado, sin guardar",
  rechazada: "con problemas, sin guardar",
};

/** Cuarta vuelta (T52): cuándo cambió por última vez. Sin la hora, la subida en curso de un colega parecía abandonada. */
function cuando(iso: string): string {
  return `cambió el ${fecha(diaEnSantiago(iso))} a las ${hora24(iso)}`;
}

function tamano(bytes: number): string {
  return bytes >= 1024 * 1024 ? `${(bytes / (1024 * 1024)).toLocaleString("es-CL", { maximumFractionDigits: 1 })} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

/**
 * Los archivos subidos que no se terminaron de guardar (revisión 12-12-2026 #13). Ocupan el espacio de la empresa (hasta 100 MB
 * sin confirmar) y antes no había dónde soltarlos: el aviso de espacio lleno pedía descartarlos sin decir dónde.
 */
export function SinTerminar({ cargas }: { cargas: CargaSinTerminar[] }) {
  if (cargas.length === 0) return null;
  return (
    <section className="datos-sin-terminar" aria-labelledby="sin-terminar">
      <h2 id="sin-terminar">Archivos sin terminar</h2>
      <p className="sec">Ocupan espacio hasta que los guardes o los descartes. Descartar no borra nada de lo que ya guardaste.</p>
      <ul>
        {cargas.map((c) => (
          <li key={c.id}>
            <span>
              <strong>{c.nombre_archivo}</strong> · {NOMBRE[c.tipo] ?? c.tipo} · {tamano(c.tamano_bytes)} · {ESTADO[c.estado] ?? c.estado} · {cuando(c.actualizado_en)}
            </span>{" "}
            <form action={descartarCarga}>
              <input type="hidden" name="id" value={c.id} />
              <input type="hidden" name="nombre" value={c.nombre_archivo} />
              <button className="btn sec" type="submit">Descartar</button>
            </form>
          </li>
        ))}
      </ul>
    </section>
  );
}
