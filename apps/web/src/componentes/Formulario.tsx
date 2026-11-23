"use client";

import { type ReactNode, useActionState, useEffect, useRef } from "react";
import { useFormStatus } from "react-dom";

import { mensajesPorCampo } from "../lib/errores_api";
import { ESTADO_INICIAL, type EstadoFormulario } from "../lib/formulario";
import { Aviso } from "./Aviso";
import { Boton } from "./Boton";
import { ContextoFormulario } from "./Campo";

export interface PropiedadesFormulario {
  accion: (anterior: EstadoFormulario, datos: FormData) => Promise<EstadoFormulario>;
  textoEnviar: string;
  textoEnviando?: string;
  children: ReactNode;
}

function BotonEnviar({ texto, textoEnviando }: { texto: string; textoEnviando: string }) {
  const { pending } = useFormStatus();
  return (
    <Boton type="submit" cargando={pending}>
      {pending ? textoEnviando : texto}
    </Boton>
  );
}

export function Formulario({ accion, textoEnviar, textoEnviando = "Enviando…", children }: PropiedadesFormulario) {
  const [estado, enviar] = useActionState(accion, ESTADO_INICIAL);
  const resumen = useRef<HTMLDivElement>(null);
  const hayResultado = estado.error !== null || estado.exito !== null;
  // Al volver con un error o un resultado, el foco va al resumen para que se lea.
  useEffect(() => {
    if (hayResultado) resumen.current?.focus();
  }, [estado, hayResultado]);
  const errores = estado.error ? mensajesPorCampo(estado.error) : {};
  return (
    <ContextoFormulario value={{ errores, valores: estado.valores }}>
      <form action={enviar} noValidate className="formulario">
        <div ref={resumen} tabIndex={-1} className="formulario__resumen">
          {estado.error ? <Aviso variante="error">{estado.error.mensaje}</Aviso> : null}
          {estado.exito ? <Aviso variante="exito">{estado.exito}</Aviso> : null}
        </div>
        {children}
        <BotonEnviar texto={textoEnviar} textoEnviando={textoEnviando} />
      </form>
    </ContextoFormulario>
  );
}
