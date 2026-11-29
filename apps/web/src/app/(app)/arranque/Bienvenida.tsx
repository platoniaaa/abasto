"use client";

import Link from "next/link";
import { useActionState, useEffect, useRef } from "react";

import { CargandoAbastin } from "../../../componentes/abastin/CargandoAbastin";
import { GloboAbastin } from "../../../componentes/abastin/GloboAbastin";
import { PREGUNTA_BIENVENIDA, RESPUESTAS_BIENVENIDA } from "./catalogo";
import type { EstadoBienvenida } from "./estado";

type Accion = (previo: EstadoBienvenida, datos: FormData) => Promise<EstadoBienvenida>;
type Props = {
  /** El nombre de la empresa recién creada, o `null` si la API no lo dio. */
  empresa: string | null;
  /** Lo que ya había respondido, si vuelve a esta pantalla. */
  dolor: string;
  accion: Accion;
};

/**
 * El último paso del alta: Abastín confirma que la empresa quedó creada y hace la única pregunta que cambia el cálculo. Con
 * «Ir a mi Inicio» se guarda (o no, con «No lo sé todavía»), el arranque queda completado y la persona llega a su Inicio.
 */
export function Bienvenida({ empresa, dolor, accion }: Props) {
  const [estado, enviar, yendo] = useActionState(accion, { error: null, dolor });
  const aviso = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (estado.error) aviso.current?.focus();
  }, [estado]);

  return (
    <form className="bienvenida" action={enviar}>
      <GloboAbastin titulo={empresa ? `Listo, ${empresa} ya está creada.` : "Listo, tu empresa ya está creada."}>
        Antes de ir a tu Inicio, una sola pregunta: con tu respuesta ajusto cuánto te sugiero comprar.
      </GloboAbastin>
      <fieldset className="bienvenida__grupo">
        <legend>
          <h1 className="bienvenida__pregunta">{PREGUNTA_BIENVENIDA}</h1>
        </legend>
        <div className="bienvenida__opciones">
          {RESPUESTAS_BIENVENIDA.map((r) => (
            <label key={r.valor} className="bienvenida__opcion">
              <input type="radio" name="dolor" value={r.valor} defaultChecked={estado.dolor === r.valor} aria-describedby={`dolor-${r.valor}`} />
              <span className="bienvenida__texto">{r.texto}</span>
              <span className="bienvenida__detalle" id={`dolor-${r.valor}`}>
                {r.detalle}
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      {estado.error && !yendo && (
        <div className="aviso error" role="alert" tabIndex={-1} ref={aviso}>
          <p>{estado.error}</p>
        </div>
      )}
      <div className="bienvenida__acciones">
        <button className="btn" type="submit" disabled={yendo}>
          Ir a mi Inicio
        </button>
        {yendo && <CargandoAbastin texto="Preparando tu Inicio" />}
      </div>
      <p className="bienvenida__nota">
        Lo demás lo afinas cuando quieras, en <Link href="/configuracion#afinar">Configuración</Link>.
      </p>
    </form>
  );
}
