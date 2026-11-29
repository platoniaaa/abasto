"use client";

import { ChevronDown } from "lucide-react";
import Link from "next/link";
import { useActionState } from "react";

import { afinar } from "../arranque/acciones";
import { type Pregunta, PREGUNTAS_PARA_AFINAR } from "../arranque/catalogo";
import type { EstadoAfinar } from "../arranque/estado";
import type { Valor } from "../arranque/respuestas";

type Props = {
  /** Lo que ya respondió en el arranque, por código. */
  respuestas: Record<string, Valor>;
  /** Sin permiso para cambiar la empresa solo se ven las respuestas. */
  puedeEditar: boolean;
};

/** La respuesta en palabras: la opción elegida o lo escrito, separados por comas. */
function enPalabras(pregunta: Pregunta, valor: Valor | undefined): string | null {
  if (!valor) return null;
  const respondidos = pregunta.campos.filter((c) => valor[c.nombre] !== undefined && valor[c.nombre] !== "");
  const partes = respondidos.map((c) => {
    const crudo = String(valor[c.nombre]);
    const texto = c.opciones?.find(([v]) => v === crudo)?.[1] ?? crudo;
    // Con un solo dato basta la respuesta; con varios, cada una lleva de qué es.
    return pregunta.campos.length === 1 ? texto : `${c.etiqueta}: ${texto}`;
  });
  // El detalle de «otro» (OB05: «Cuaderno», «Sistema de ventas») no es un campo de la pregunta, pero dice más que «Otro».
  const detalle = typeof valor.sistema_ventas_detalle === "string" && valor.sistema_ventas_detalle !== "" ? ` (${valor.sistema_ventas_detalle})` : "";
  return partes.length > 0 ? partes.join(", ") + detalle : null;
}

function UnaPregunta({ pregunta, guardada, puedeEditar }: { pregunta: Pregunta; guardada: Valor | undefined; puedeEditar: boolean }) {
  const [estado, enviar, guardando] = useActionState<EstadoAfinar, FormData>(afinar.bind(null, pregunta.codigo), { error: null, guardado: null });
  const valor = estado.guardado ?? guardada;
  const respuesta = enPalabras(pregunta, valor);
  const id = `afinar-${pregunta.codigo}`;
  return (
    <li className="afinar__pregunta">
      <details>
        <summary>
          <span className="afinar__titulo">{pregunta.titulo}</span>
          <span className="afinar__respuesta">{respuesta ?? pregunta.siNoResponde}</span>
          <ChevronDown className="afinar__abrir" size={20} strokeWidth={1.75} aria-hidden="true" />
        </summary>
        <div className="afinar__cuerpo">
          <p>{pregunta.texto}</p>
          {puedeEditar ? (
            <form className="form-col" action={enviar} key={JSON.stringify(valor ?? {})}>
              {pregunta.campos.map((c) => {
                const campo = `${id}-${c.nombre}`;
                const actual = valor?.[c.nombre];
                return (
                  <div className="campo" key={c.nombre}>
                    <label htmlFor={campo}>
                      {c.etiqueta}
                      {c.opcional && <span className="afinar__opcional"> (opcional)</span>}
                    </label>
                    {c.tipo === "opciones" ? (
                      <select id={campo} name={c.nombre} required={!c.opcional} defaultValue={actual === undefined ? "" : String(actual)}>
                        <option value="" disabled={!c.opcional}>
                          Elige una opción
                        </option>
                        {c.opciones?.map(([v, t]) => (
                          <option key={v} value={v}>
                            {t}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input id={campo} name={c.nombre} type={c.tipo === "numero" ? "number" : "text"} min={0} required={!c.opcional} defaultValue={actual === undefined ? "" : String(actual)} />
                    )}
                  </div>
                );
              })}
              {estado.error && !guardando && (
                <p className="error-campo" role="alert">
                  {estado.error}
                </p>
              )}
              {estado.guardado && !guardando && (
                <p className="afinar__listo" role="status">
                  Listo, lo uso desde el próximo cálculo.
                </p>
              )}
              <div>
                <button className="btn sec2" type="submit" disabled={guardando}>
                  Guardar
                </button>
              </div>
            </form>
          ) : (
            <p className="sec">Solo quien administra la empresa puede cambiar esta respuesta.</p>
          )}
        </div>
      </details>
    </li>
  );
}

/**
 * «Afinar las sugerencias»: las preguntas del arranque que ya no se hacen al registrarse (OB02 a OB15). Se responden cuando la
 * persona quiera, una por una, con las mismas acciones del arranque; sin responder, rige lo que dice cada una. Las de proveedores
 * (OB10 a OB13) se completan en la ficha de cada proveedor.
 */
export function AfinarSugerencias({ respuestas, puedeEditar }: Props) {
  const generales = PREGUNTAS_PARA_AFINAR.filter((p) => !p.porProveedor);
  return (
    <>
      <ul className="lista-limpia afinar">
        {generales.map((p) => (
          <UnaPregunta key={p.codigo} pregunta={p} guardada={respuestas[p.codigo]} puedeEditar={puedeEditar} />
        ))}
      </ul>
      <p className="afinar__proveedores">
        Plazos, días de pedido y montos mínimos van por proveedor. <Link href="/proveedores">Completa tus proveedores</Link>
      </p>
    </>
  );
}
