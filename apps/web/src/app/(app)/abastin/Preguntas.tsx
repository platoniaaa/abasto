// Las preguntas de Abasto por orden (05 RF-ABA-152): «¿Envío la orden a X por $Y?» con tres respuestas. Nada sale al proveedor
// sin el clic de la persona; si quien responde no aprueba (Comprador), su «dale» pide el visto bueno de un Administrador.
// Sin JavaScript: «Ahora no» abre su formulario corto con <details>.
import Link from "next/link";

import {
  BOTON_AHORA_NO,
  BOTON_AJUSTAR,
  BOTON_LISTO,
  CAMPO_ALGO_MAS,
  CIERRE,
  MOTIVOS,
  type Pregunta,
  type RespuestaPregunta,
  botonDale,
  encabezadoPreguntas,
} from "./companero";

type Accion = (datos: FormData) => void | Promise<void>;

/** El formulario corto de «Ahora no»: el motivo y «¿Algo más?» son opcionales. `describe` es el id del texto de la pregunta:
 * con varias preguntas, el lector de pantalla dice de qué orden es cada «Listo». */
export function FormAhoraNo({ id, accion, describe }: { id: string; accion: Accion; describe?: string }) {
  return (
    <form action={accion} className="pregunta-abasto__ahora-no" aria-describedby={describe}>
      <fieldset className="sin-borde">
        <legend className="sec">¿Por qué no ahora? (opcional)</legend>
        {MOTIVOS.map((m) => (
          <label className="check" key={m.valor}>
            <input type="radio" name="motivo" value={m.valor} /> {m.texto}
          </label>
        ))}
      </fieldset>
      <div className="campo">
        <label htmlFor={`${id}-texto`}>{CAMPO_ALGO_MAS}</label>
        <input id={`${id}-texto`} name="texto" type="text" maxLength={140} />
      </div>
      <button className="btn sec2 peq" type="submit" aria-describedby={describe}>{BOTON_LISTO}</button>
    </form>
  );
}

export function ListaPreguntas({
  preguntas,
  esperas,
  accion,
}: {
  preguntas: Pregunta[];
  esperas: string[];
  accion: (orden: string, respuesta: RespuestaPregunta) => Accion;
}) {
  if (preguntas.length === 0 && esperas.length === 0) return null;
  return (
    <div className="preguntas-abasto">
      {preguntas.length > 0 && <p className="mensaje-abastin__texto">{encabezadoPreguntas(preguntas.length)}</p>}
      <ul className="lista-limpia">
        {preguntas.map((p) => {
          // Cada botón apunta al texto de su pregunta (proveedor y monto): con varias, no son tres «Dale» iguales.
          const idTexto = `pregunta-${p.pregunta_id}`;
          return (
          <li className="pregunta-abasto fila-dato" key={p.pregunta_id}>
            <div>
              <p className="sin-margen" id={idTexto}><strong>{p.texto}</strong></p>
              <p className="sec sin-margen">
                OC N° {p.numero}. <Link href={`/ordenes/${p.orden_id}`}>Ver el detalle</Link>
              </p>
            </div>
            <div className="acciones-fila">
              <form action={accion(p.orden_id, "dale")}>
                <button className="btn peq" type="submit" aria-describedby={idTexto}>{botonDale(p)}</button>
              </form>
              <form action={accion(p.orden_id, "ajustar")}>
                <button className="btn sec2 peq" type="submit" aria-describedby={idTexto}>{BOTON_AJUSTAR}</button>
              </form>
              <details>
                <summary className="btn fantasma peq" aria-describedby={idTexto}>{BOTON_AHORA_NO}</summary>
                <FormAhoraNo id={`ahora-no-${p.pregunta_id}`} accion={accion(p.orden_id, "ahora_no")} describe={idTexto} />
              </details>
            </div>
          </li>
          );
        })}
      </ul>
      {esperas.map((e) => (
        <p className="aviso mt" role="status" key={e}>{e}</p>
      ))}
      {preguntas.length > 0 && <p className="sec">{CIERRE}</p>}
    </div>
  );
}
